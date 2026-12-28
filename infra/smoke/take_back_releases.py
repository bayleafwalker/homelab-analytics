"""One step of take-back-releases.sh, run inside a release's own container.

Starts that release's API on the shared data and talks to it over HTTP. It uses
only what every released image holds. Synthetic data.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API = "http://127.0.0.1:8080"
STATE = Path("/data/smoke-state.json")
LOG = Path("/tmp/api.log")
#: Differ between two reads of the same figures.
VOLATILE = {"generated_at", "computed_at", "refreshed_at", "captured_at", "as_of", "assessed_at"}

ACCOUNT_HEADER = (
    '"Kirjauspäivä";"Arvopäivä";"Määrä EUROA";"Laji";"Selitys";"Saaja/Maksaja";'
    '"Saajan tilinumero";"Saajan pankin BIC";"Viite";"Viesti";"Arkistointitunnus"\n'
)
CARD_HEADER = (
    '"Kirjauspäivä";"Arvopäivä";"Määrä";"Kurssi";"Selite";"Maksaja";"Saaja";"Arkistointitunnus"\n'
)


def account_file(*rows: tuple[str, ...]) -> bytes:
    """Rows of (day, amount, payee, bank reference), and the payee's account number if known."""
    return (
        ACCOUNT_HEADER
        + "".join(
            f"{day};{day};{amount};162;X;{payee};{''.join(number)};;r;;{ref}\n"
            for day, amount, payee, ref, *number in rows
        )
    ).encode()


# The same bank reference on two accounts is one move between them.
FILES = {
    "Current": account_file(
        ("2026-01-02", "2500,00", "Example Employer", "20260102/SYN/0001"),
        ("2026-01-05", "-12,50", "Example Cafe", "20260105/SYN/A002"),
        ("2026-01-05", "-12,50", "Example Cafe", "20260105/SYN/A003"),
        ("2026-01-10", "-300,00", "Example Holder", "20260110/SYN/MOVE1"),
        ("2026-02-02", "2500,00", "Example Employer", "20260202/SYN/0004"),
        # Pays the card, which the card's own file shows as money in.
        ("2026-02-10", "-9,00", "Example Card Company", "20260210/SYN/0005", "FI0000000000007741"),
    ),
    "Joint household": account_file(
        ("2026-01-10", "300,00", "Example Holder", "20260110/SYN/MOVE1"),
        ("2026-01-15", "-85,40", "Example Grocer", "20260115/SYN/B001"),
        ("2026-02-15", "-91,10", "Example Grocer", "20260215/SYN/B002"),
        ("2026-02-20", "-50,00", "Example Holder", "20260220/SYN/MOVE2"),
    ),
    "Savings": account_file(
        ("2026-02-20", "50,00", "Example Holder", "20260220/SYN/MOVE2"),
        ("2026-03-01", "1,25", "Example Bank", "20260301/SYN/C001"),
    ),
    "Card": (
        CARD_HEADER
        + "2026-01-03;2026-01-02;-9;EUR;OSTO;;Example Cafe;20260103000001\n"
        + "2026-02-05;2026-02-04;-29.9;EUR;OSTO;Example Holder;Example Books;20260205000002\n"
        + "2026-02-11;2026-02-11;9;EUR;SUORITUS;Example Holder;;20260211000004\n"
        + "2026-03-05;2026-03-04;-19.9;EUR;OSTO;;Example Books;20260305000003\n"
    ).encode("utf-8-sig"),
}

BUDGET_HEADER = "budget_name,category,period_type,target_amount,currency,effective_from,effective_to\n"
#: Files of the other kinds, by the upload page that takes them.
FILES |= {
    "budgets": (
        BUDGET_HEADER
        + "Food,groceries,monthly,400.00,EUR,2026-01,\n"
        + "Food,groceries,monthly,420.00,EUR,2026-02,\n"
    ).encode(),
    "loan-repayments": (
        "loan_id,loan_name,lender,loan_type,principal,annual_rate,term_months,start_date,"
        "payment_frequency,repayment_date,payment_amount,principal_portion,interest_portion,"
        "extra_amount,currency\n"
        "loan-1,Example Loan,Example Bank,personal,10000,0.03,48,2025-01-01,monthly,"
        "2026-01-01,221.34,196.34,25.00,,EUR\n"
    ).encode(),
    "subscriptions": (
        "service_name,provider,billing_cycle,amount,currency,start_date,end_date\n"
        "Example Music,Example Provider,monthly,10.99,EUR,2026-01-01,\n"
    ).encode(),
    "contract-prices": (
        "contract_name,provider,contract_type,price_component,billing_cycle,unit_price,currency,"
        "quantity_unit,valid_from,valid_to\n"
        "Example Power,Example Energy,electricity,energy,per_kwh,0.0520,EUR,kWh,2026-01-01,\n"
    ).encode(),
}
#: The same days of "Current" in a plain file: one booking the same, one with
#: another payee, one a day earlier, and one that only this file has.
PLAIN = (
    b"booked_at,account_id,counterparty_name,amount,currency,description\n"
    b"2026-01-02,Current,Example Employer,2500.00,EUR,\n"
    b"2026-01-05,Current,CAFE EXAMPLE OY,-12.50,EUR,\n"
    b"2026-01-09,Current,Example Holder,-300.00,EUR,\n"
    b"2026-01-20,Current,Example Kiosk,-3.70,EUR,\n"
    b"2026-02-10,Current,Example Card Company,-9.00,EUR,\n"
)
OTHER_KINDS = ("budgets", "loan-repayments", "subscriptions", "contract-prices")
#: Repeats a row of the first budget file with another amount.
LATER_BUDGET = (BUDGET_HEADER + "Food,groceries,monthly,450.00,EUR,2026-02,\n").encode()


def call(method: str, path: str, body: bytes | None = None, kind: str = "application/json"):
    request = urllib.request.Request(API + path, body, {"content-type": kind}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        text = error.read().decode(errors="replace")
        try:
            return error.code, json.loads(text)
        except ValueError:
            return error.code, text


def upload(account: str, source: bytes, expected: int = 201) -> str:
    """``account`` is an account, or another kind of file."""
    edge = "smoke-boundary"
    fields = (
        {"upload_path": f"/upload/{account}", "source_name": "smoke"}
        if account in OTHER_KINDS
        else {"account_id": account}
    )
    head = "".join(
        f'--{edge}\r\ncontent-disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        for name, value in fields.items()
    ) + (
        f'--{edge}\r\ncontent-disposition: form-data; name="file"; filename="{account}.csv"\r\n'
        "content-type: text/csv\r\n\r\n"
    )
    status, answer = call(
        "POST",
        f"/ingest/{'configured-csv' if account in OTHER_KINDS else 'account-transactions'}",
        head.encode() + source + f"\r\n--{edge}--\r\n".encode(),
        f"multipart/form-data; boundary={edge}",
    )
    assert status == expected, (account, status, answer)
    return str(answer["run"]["run_id"])


def change(run_id: str, action: str) -> None:
    status, answer = call("POST", f"/runs/{run_id}/{action}", b"{}")
    assert status == 200 and answer["figures_updated"], (run_id, action, status, answer)


def _settled(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _settled(v) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return sorted((_settled(item) for item in value), key=lambda i: json.dumps(i, sort_keys=True))
    return value


def figures() -> dict[str, Any]:
    """Every report that this release publishes and that needs no input."""
    _, spec = call("GET", "/openapi.json")
    found = {}
    for path, operations in spec["paths"].items():
        if not path.startswith("/reports/") or "{" in path or "get" not in operations:
            continue
        if any(p.get("required") for p in operations["get"].get("parameters", [])):
            continue
        status, answer = call("GET", path)
        assert status in (200, 404), (path, status, answer)  # 404: not published yet.
        found[path] = _settled(answer) if status == 200 else None
    assert found["/reports/monthly-cashflow"] is not None
    return found


def same(left: dict[str, Any], right: dict[str, Any], what: str) -> None:
    shared = left.keys() & right.keys()
    different = [path for path in sorted(shared) if left[path] != right[path]]
    for path in different:
        print(f"{path}\n  {left[path]}\n  {right[path]}", file=sys.stderr)
    assert not different, f"{what}: {different}"
    print(f"{what}: {len(shared)} reports equal")


def step(name: str, arguments: list[str], state: dict[str, Any]) -> None:
    if name == "import":
        for account in arguments:
            state["runs"][account] = upload(account, FILES[account])
        state["figures"] = figures()
    elif name == "take-back":
        same(state["figures"], figures(), "after the upgrade")
        for account, run_id in state["runs"].items():
            change(run_id, "take-back")
            without = figures()
            assert without != state["figures"], f"{account} still counts"
            change(run_id, "bring-back")
            same(state["figures"], figures(), f"{account} taken back and brought back")
        # The same file under another name, then as it was.
        wrong = state["runs"]["Savings"]
        change(wrong, "take-back")
        renamed = upload("Holiday savings", FILES["Savings"])
        change(renamed, "take-back")
        change(wrong, "bring-back")
        same(state["figures"], figures(), "loaded under another name and undone")
        # A second file that says something else about the same row, and undone.
        later = upload("budgets", LATER_BUDGET)
        assert figures() != state["figures"], "the later budget does not count"
        change(later, "take-back")
        same(state["figures"], figures(), "a later budget loaded and undone")
        # A plain file of the same days: asked about, then each booking counts once.
        waiting = upload("Current", PLAIN, expected=409)
        same(state["figures"], figures(), "a file that waits for an answer")
        _, shown = call("GET", f"/runs/{waiting}/overlap")
        # The bank has the cafe twice on that day: nothing is suggested then, and a
        # person says that it is one of them.
        answers = [
            {
                "row": q["row"]["key"],
                "same_as": q["suggested"] if q["certain"] else q["candidates"][0]["key"],
            }
            for q in shown["questions"]
        ]
        assert answers, shown
        status, answer = call(
            "POST", f"/runs/{waiting}/overlap", json.dumps({"answers": answers}).encode()
        )
        assert status == 200 and answer["state"] == "counts", (status, answer)
        state["plain"] = answer["run_id"]
        state["with_plain"] = figures()
        spent = [
            sum(float(row["expense"]) for row in found["/reports/monthly-cashflow"]["rows"])
            for found in (state["figures"], state["with_plain"])
        ]
        assert abs(spent[1] - spent[0] - 3.7) < 0.001, spent
        for run_id in (state["runs"]["Current"], state["plain"]):
            change(run_id, "take-back")
            change(run_id, "bring-back")
            same(state["with_plain"], figures(), "one of two files of the same days undone")
        # Say that the card is one's own: its payment no longer counts twice.
        _, own = call("GET", "/own-accounts")
        (question,) = own["questions"]
        status, answer = call(
            "POST",
            f"/own-accounts/questions/{question['run_id']}/{question['row_number']}",
            json.dumps({"own": True, "account_id": "Card"}).encode(),
        )
        assert status == 200 and answer["figures_updated"], (status, answer)
        state["answer"] = answer["answer_id"]
        state["own_card"] = figures()
        assert state["own_card"] != state["with_plain"], "the card payment still counts twice"
        # Leave one out, for the release before this one to read.
        change(state["runs"]["Card"], "take-back")
        state["without_card"] = figures()
    elif name == "revert":
        same(state["without_card"], figures(), "the previous release on this data")
        upload("Savings", FILES["Savings"], expected=409)  # Still counts.
        state["card_again"] = upload("Card", FILES["Card"])  # Taken back, so it may be loaded.
        same(state["own_card"], figures(), "loaded again by the previous release")
        state["late"] = upload(
            "Current", account_file(("2026-04-01", "-7,00", "Example Cafe", "20260401/SYN/D001"))
        )
        state["with_late"] = figures()
    elif name == "again":
        same(state["with_late"], figures(), "after going forward again")
        change(state["late"], "take-back")
        same(state["own_card"], figures(), "the previous release's late import undone")
        change(state["card_again"], "take-back")
        same(state["without_card"], figures(), "the previous release's second load undone")
        change(state["runs"]["Card"], "bring-back")
        same(state["own_card"], figures(), "everything back as it was")
        status, answer = call("POST", f"/own-accounts/{state['answer']}/take-back", b"{}")
        assert status == 200 and answer["figures_updated"], (status, answer)
        same(state["with_plain"], figures(), "the answer about the card undone")
        change(state["plain"], "take-back")
        same(state["figures"], figures(), "the plain file of the same days undone")
    else:
        raise SystemExit(f"unknown step {name}")


def migrate() -> None:
    """As `make db-migrate-postgres`, which the image does not carry."""
    import psycopg

    from packages.storage.migration_runner import apply_pending_postgres_migrations

    for part in ("postgres", "postgres_run_metadata"):
        with psycopg.connect(os.environ["HOMELAB_ANALYTICS_POSTGRES_DSN"]) as connection:
            apply_pending_postgres_migrations(connection, Path("migrations") / part)


def main() -> None:
    name, *arguments = sys.argv[1:]
    if name == "migrate":
        migrate()
        return
    state = json.loads(STATE.read_text()) if STATE.exists() else {"runs": {}}
    with LOG.open("wb") as log:
        api = subprocess.Popen(
            [sys.executable, "-m", "apps.api.main"], stdout=log, stderr=subprocess.STDOUT
        )
    try:
        for _ in range(120):
            assert api.poll() is None, "the API stopped while starting"
            try:
                urllib.request.urlopen(API + "/ready", timeout=5)
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise AssertionError("the API did not become ready")
        step(name, arguments, state)
    except BaseException:
        print(LOG.read_text(errors="replace")[-8000:], file=sys.stderr)
        raise
    finally:
        api.terminate()
        api.wait(30)
    STATE.write_text(json.dumps(state))


if __name__ == "__main__":
    main()
