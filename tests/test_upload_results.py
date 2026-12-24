"""Acceptance: every upload of a built-in file kind ends in a truthful result.

The result is one of: done, already imported, not imported, saved but not in
reports, or unknown (only the web app can end in the last one).

API shape the tests require:

* every run object (the upload response's ``run``, ``GET /runs`` and
  ``GET /runs/{id}``) has ``awaiting_reports`` and ``failure_cause``, which is
  null, "file_problem", "conflict", "busy", "interrupted" or "server_fault";
* a saved upload that failed answers with its run, whatever the status code;
* a repeat of a file also carries ``existing_run``, the run of the first send,
  unless ``run`` already is that run;
* ``GET /runs?sha256=<hex>`` returns only runs of the file with that fingerprint.
"""

from __future__ import annotations

import contextlib
import hashlib
import threading
import time
from pathlib import Path

import pytest

from packages.pipelines.transformation_service import TransformationService
from packages.storage.duckdb_store import WarehouseBusyError
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_attention_record_api import DuckPublicationStore
from tests.test_saved_uploads import Install

FIXTURES = Path(__file__).parent / "fixtures"
ACCOUNT_PATH = "/ingest/account-transactions"
CONFIGURED_PATH = "/ingest/configured-csv"

# kind -> (fixture, loader, fact table, a column the loader writes)
KINDS = {
    "account": (
        "account_transactions_valid.csv",
        "load_transactions",
        "fact_transaction",
        "description",
    ),
    "subscriptions": (
        "subscriptions_valid.csv",
        "load_subscriptions",
        "fact_subscription_charge",
        "amount",
    ),
    "contract-prices": (
        "contract_prices_valid.csv",
        "load_contract_prices",
        "fact_contract_price",
        "unit_price",
    ),
    "budgets": (
        "budgets_valid.csv",
        "load_budget_targets",
        "fact_budget_target",
        "target_amount",
    ),
    "loan-repayments": (
        "loan_repayments_valid.csv",
        "load_loan_repayments",
        "fact_loan_repayment",
        "payment_amount",
    ),
}
ALL_KINDS = sorted(KINDS)


class Killed(BaseException):
    """The process dies: no handler in the app gets to run."""


def _content(kind: str) -> bytes:
    return (FIXTURES / KINDS[kind][0]).read_bytes()


def _upload(client, kind: str, content: bytes | None = None, **extra: str):
    path = ACCOUNT_PATH if kind == "account" else CONFIGURED_PATH
    data = {"source_name": "t", **extra}
    if kind != "account":
        data["upload_path"] = f"/upload/{kind}"
    return client.post(
        path,
        data=data,
        files={"file": ("export.csv", content or _content(kind), "text/csv")},
    )


def _body(response) -> dict:
    assert response.headers["content-type"].startswith("application/json"), (
        f"bare {response.status_code}: {response.text[:200]}"
    )
    return response.json()


def _run_of(response) -> dict:
    body = _body(response)
    assert "run" in body, f"{response.status_code} names no run: {body}"
    return body["run"]


def _first_run_of(response) -> dict:
    """The run a repeat points at: the first send's."""
    body = _body(response)
    assert "existing_run" in body or "run" in body, body
    return body.get("existing_run") or body["run"]


def _detail(client, run_id: str) -> dict:
    response = client.get(f"/runs/{run_id}")
    assert response.status_code == 200, response.text
    return response.json()["run"]


def _assert_saved(run: dict, cause: str) -> None:
    assert run["passed"] is True
    assert run["status"] == "landed"
    assert run["awaiting_reports"] is True
    assert run["failure_cause"] == cause


def _assert_done(run: dict) -> None:
    assert run["awaiting_reports"] is False
    assert run["failure_cause"] is None


def _break_column(install: Install, kind: str) -> None:
    _, _, table, column = KINDS[kind]
    install.warehouse.execute(f"ALTER TABLE {table} RENAME COLUMN {column} TO {column}_gone")


def _restore_column(install: Install, kind: str) -> None:
    _, _, table, column = KINDS[kind]
    install.warehouse.execute(f"ALTER TABLE {table} RENAME COLUMN {column}_gone TO {column}")


def _rows(install: Install, kind: str) -> int:
    return install.warehouse.fetchall(f"SELECT COUNT(*) FROM {KINDS[kind][2]}")[0][0]


def _raise_from(monkeypatch, target: type, name: str, error: BaseException, *, on_call: int = 1):
    """Raise ``error`` on the given call only."""
    original = getattr(target, name)
    calls = {"count": 0}

    def wrapper(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == on_call:
            raise error
        return original(*args, **kwargs)

    monkeypatch.setattr(target, name, wrapper)
    return calls


# --- done -------------------------------------------------------------------


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_a_good_upload_is_done(tmp_path: Path, kind: str) -> None:
    client = Install(tmp_path).client()
    response = _upload(client, kind)
    assert response.status_code == 201, response.text
    _assert_done(_run_of(response))
    _assert_done(_detail(client, _run_of(response)["run_id"]))


# --- saved is never called failed -------------------------------------------


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_a_server_fault_returns_the_saved_run_and_keeps_the_cause(
    tmp_path: Path, kind: str
) -> None:
    install = Install(tmp_path)
    client = install.client()
    _break_column(install, kind)

    run = _run_of(_upload(client, kind))

    _assert_saved(run, "server_fault")
    # After a reload and a restart.
    _assert_saved(_detail(install.client(), run["run_id"]), "server_fault")
    listed = install.client().get("/runs").json()["runs"]
    _assert_saved(next(r for r in listed if r["run_id"] == run["run_id"]), "server_fault")


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_sending_again_during_a_server_fault_still_says_saved(
    tmp_path: Path, kind: str
) -> None:
    install = Install(tmp_path)
    client = install.client()
    _break_column(install, kind)
    first = _run_of(_upload(client, kind))

    again = _first_run_of(_upload(client, kind))

    assert again["run_id"] == first["run_id"]
    _assert_saved(again, "server_fault")


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_retry_during_a_server_fault_returns_the_saved_run(tmp_path: Path, kind: str) -> None:
    install = Install(tmp_path)
    client = install.client()
    _break_column(install, kind)
    first = _run_of(_upload(client, kind))

    retried = _run_of(client.post(f"/runs/{first['run_id']}/retry"))

    assert retried["run_id"] == first["run_id"]
    _assert_saved(retried, "server_fault")


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_once_the_fault_is_gone_the_same_file_finishes_and_the_cause_clears(
    tmp_path: Path, kind: str
) -> None:
    install = Install(tmp_path)
    client = install.client()
    _break_column(install, kind)
    first = _run_of(_upload(client, kind))
    _restore_column(install, kind)

    again = _first_run_of(_upload(client, kind))

    assert again["run_id"] == first["run_id"]
    _assert_done(again)
    _assert_done(_detail(client, first["run_id"]))
    assert _rows(install, kind) > 0


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_a_busy_warehouse_is_saved_with_cause_busy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    install = Install(tmp_path)
    client = install.client()
    _raise_from(
        monkeypatch,
        TransformationService,
        KINDS[kind][1],
        WarehouseBusyError("warehouse.duckdb", 4, RuntimeError("locked")),
    )

    run = _run_of(_upload(client, kind))

    _assert_saved(run, "busy")
    _assert_saved(_detail(install.client(), run["run_id"]), "busy")


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_an_import_killed_midway_reads_as_interrupted_after_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    install = Install(tmp_path)
    _raise_from(monkeypatch, TransformationService, KINDS[kind][1], Killed())
    # The test client may raise or answer 500; a real process would just be gone.
    with contextlib.suppress(BaseException):
        _upload(install.client(), kind)

    client = install.client()
    fingerprint = hashlib.sha256(_content(kind)).hexdigest()
    [run] = client.get("/runs", params={"sha256": fingerprint}).json()["runs"]

    _assert_saved(run, "interrupted")


# --- done means in the reports ----------------------------------------------


@pytest.mark.parametrize("publication", [1, 2])
def test_not_done_until_every_report_is_published(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, publication: int
) -> None:
    install = Install(tmp_path)
    client = install.client()
    calls = _raise_from(
        monkeypatch,
        DuckPublicationStore,
        "replace_rows",
        RuntimeError("publish"),
        on_call=publication,
    )

    run = _run_of(_upload(client, "account"))

    assert calls["count"] >= publication, "the publication was never reached"
    _assert_saved(run, "server_fault")
    _assert_saved(_detail(client, run["run_id"]), "server_fault")


# --- lookup by fingerprint --------------------------------------------------


def test_a_run_is_found_by_the_file_fingerprint(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    wanted = _run_of(_upload(client, "subscriptions"))
    _upload(client, "budgets")

    found = client.get(
        "/runs", params={"sha256": hashlib.sha256(_content("subscriptions")).hexdigest()}
    ).json()

    assert [run["run_id"] for run in found["runs"]] == [wanted["run_id"]]
    _assert_done(found["runs"][0])
    unknown = client.get("/runs", params={"sha256": "0" * 64}).json()
    assert unknown["runs"] == []


def test_the_lookup_reaches_past_the_first_page_of_runs(tmp_path: Path) -> None:
    client = Install(tmp_path).client()
    wanted = _run_of(_upload(client, "account"))
    _upload(client, "subscriptions")

    found = client.get(
        "/runs",
        params={"sha256": hashlib.sha256(_content("account")).hexdigest(), "limit": 1},
    ).json()

    assert [run["run_id"] for run in found["runs"]] == [wanted["run_id"]]


# --- one file, one import ---------------------------------------------------


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_a_repeat_points_at_the_first_import(tmp_path: Path, kind: str) -> None:
    install = Install(tmp_path)
    client = install.client()
    first = _run_of(_upload(client, kind))
    rows = _rows(install, kind)

    response = _upload(client, kind)

    assert response.status_code < 500
    original = _first_run_of(response)
    assert original["run_id"] == first["run_id"]
    _assert_done(original)
    assert _rows(install, kind) == rows


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_a_double_click_shows_the_first_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    control = Install(tmp_path / "control")
    _upload(control.client(), kind)
    install = Install(tmp_path / "clicked")
    client = install.client()
    loader = KINDS[kind][1]
    original = getattr(TransformationService, loader)
    loading = threading.Event()

    def slow(*args, **kwargs):
        loading.set()
        time.sleep(1.0)
        return original(*args, **kwargs)

    monkeypatch.setattr(TransformationService, loader, slow)
    responses: dict = {}

    def click(name: str) -> None:
        responses[name] = _upload(client, kind)

    clicks = [threading.Thread(target=click, args=(name,)) for name in ("first", "second")]
    clicks[0].start()
    assert loading.wait(10)
    clicks[1].start()
    for thread in clicks:
        thread.join(30)

    first = _run_of(responses["first"])
    second = _first_run_of(responses["second"])
    assert responses["second"].status_code < 500
    assert second["run_id"] == first["run_id"]
    _assert_done(second)
    assert _rows(install, kind) == _rows(control, kind)


# --- causes that are the file's or the stored data's ------------------------


@pytest.mark.parametrize("content", [b"%PDF-1.7\n\x00\xff\xfe", b"wrong,columns\n1,2\n"])
@pytest.mark.parametrize("kind", ALL_KINDS)
def test_an_unreadable_file_is_not_imported(tmp_path: Path, kind: str, content: bytes) -> None:
    install = Install(tmp_path)
    client = install.client()

    response = _upload(client, kind, content)

    assert 400 <= response.status_code < 500, response.text
    body = _body(response)
    if "run" not in body:
        # Refused before saving: {detail} is how the web app knows that.
        assert body["detail"]
        assert client.get("/runs").json()["runs"] == []
        return
    run = _detail(install.client(), body["run"]["run_id"])
    assert run["passed"] is False
    assert run["awaiting_reports"] is False
    assert run["failure_cause"] == "file_problem"


@pytest.mark.parametrize(
    "kind", ["budgets", "contract-prices", "loan-repayments", "subscriptions"]
)
def test_rows_already_stored_are_a_conflict_not_a_bare_error(tmp_path: Path, kind: str) -> None:
    client = Install(tmp_path).client()
    _upload(client, kind)

    run = _run_of(_upload(client, kind, _content(kind) + b"\n\n"))

    # Either the repeated rows are absorbed, or the saved file says why not.
    if run["awaiting_reports"]:
        _assert_saved(run, "conflict")
        _assert_saved(_detail(client, run["run_id"]), "conflict")
    else:
        _assert_done(run)


def test_bookings_held_by_another_account_are_refused_with_nothing_saved(
    tmp_path: Path,
) -> None:
    client = Install(tmp_path).client()
    export = (FIXTURES / "op_account_export_synthetic.csv").read_bytes()
    assert _upload(client, "account", export, account_id="A").status_code == 201

    refused = _upload(client, "account", export + b"\n", account_id="B")

    assert refused.status_code == 400
    assert "'A'" in _body(refused)["detail"]
    assert len(client.get("/runs").json()["runs"]) == 1


def test_a_fault_before_the_run_is_recorded_does_not_claim_a_saved_import(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = Install(tmp_path).client()
    _raise_from(monkeypatch, RunMetadataRepository, "create_run", RuntimeError("disk"))

    response = _upload(client, "account")

    assert response.status_code >= 500
    assert '"run"' not in response.text
    assert client.get("/runs").json()["runs"] == []
