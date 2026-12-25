"""Taking back an import leaves the figures of an install that never had it.

The numbers in the names are the acceptance criteria. All data is synthetic.
"""

from __future__ import annotations

import random
import threading
from pathlib import Path

import pytest

from packages.pipelines import import_changes as settling
from packages.pipelines.csv_validation import ColumnContract, ColumnType, DatasetContract
from packages.pipelines.transformation_service import TransformationService
from packages.storage.blob import FilesystemBlobStore
from packages.storage.duckdb_store import WarehouseBusyError
from packages.storage.landing_service import LandingService
from packages.storage.run_metadata import RunMetadataRepository
from tests.take_back_support import Household, assert_same_figures, csv
from tests.test_attention_record_api import DuckPublicationStore
from tests.test_saved_uploads import _fail_once

FIRST = csv(("2026-01-03", "Joint", "Grocer", "-40.00"), ("2026-01-05", "Joint", "Employer", "900"))
SECOND = csv(
    ("2026-01-09", "Joint", "Cafe", "-7.50"),
    ("2026-02-02", "Joint", "Power", "-80.00"),
    ("2026-02-02", "Joint", "Power", "-80.00"),
)
# Shares the Cafe row with SECOND, and knows more about it.
THIRD = csv(
    ("2026-01-09", "Joint", "Cafe", "-7.50", "with a friend"),
    ("2026-01-20", "Joint", "Pharmacy", "-12.00"),
)


@pytest.fixture()
def home(tmp_path: Path) -> Household:
    return Household(tmp_path / "home")


@pytest.fixture()
def other(tmp_path: Path) -> Household:
    return Household(tmp_path / "other")


def test_1_taken_back_equals_never_imported(home: Household, other: Household) -> None:
    home.imported(FIRST)
    second = home.imported(SECOND)
    home.imported(THIRD)
    response = home.take_back(second)
    assert response.status_code == 200, response.text
    assert response.json()["figures_updated"] is True

    other.imported(FIRST)
    other.imported(THIRD)
    assert_same_figures(home, other)


def test_2_brought_back_equals_never_taken_back(home: Household, other: Household) -> None:
    for household in (home, other):
        household.imported(FIRST)
        second = household.imported(SECOND)
        household.imported(THIRD)
        if household is home:
            home.take_back(second)
            assert home.bring_back(second).status_code == 200
    assert_same_figures(home, other)


@pytest.mark.parametrize("out", [0, 1])
def test_either_of_two_overlapping_files_can_be_taken_back(
    home: Household, other: Household, out: int
) -> None:
    files = [SECOND, THIRD]
    runs = [home.imported(source) for source in files]
    assert home.take_back(runs[out]).status_code == 200
    other.imported(files[1 - out])
    assert_same_figures(home, other)


def test_4_without_imports_the_tables_are_empty(home: Household) -> None:
    run = home.imported(SECOND)
    assert home.take_back(run).status_code == 200
    cashflow = home.client.get("/reports/monthly-cashflow")
    assert cashflow.status_code == 200
    assert cashflow.json()["rows"] == []
    published = home.published()
    assert not published["rpt_current_dim_account"]
    assert not published["rpt_current_dim_counterparty"]
    assert not published["mart_spend_by_category_monthly"]
    for mart in (
        "mart_affordability_ratios",
        "mart_household_overview",
        "mart_current_operating_baseline",
    ):
        assert not published[mart], mart
    for report in ("affordability-ratios", "household-overview", "operating-baseline"):
        response = home.client.get(f"/reports/{report}")
        assert response.status_code == 200, response.text
        assert response.json()["rows"] == [], report


def test_5_the_same_file_can_go_to_another_account(tmp_path: Path) -> None:
    from tests.test_overlapping_file_kinds import op_export

    source = op_export("2026-01-02", "2026-01-15")
    home, other = Household(tmp_path / "home"), Household(tmp_path / "other")
    wrong = home.imported(source, account="Joint")
    refused = home.upload(source, account="Savings")
    assert refused.status_code == 400
    assert refused.json()["blocked_by_run_id"] == wrong
    assert "export.csv, imported" in refused.json()["detail"]
    assert "under Joint" in refused.json()["detail"]
    assert "take it back" in refused.json()["detail"]

    assert home.take_back(wrong).status_code == 200
    right = home.imported(source, account="Savings")
    other.imported(source, account="Savings")
    assert_same_figures(home, other)

    # Both at once would count the bookings twice.
    refused = home.bring_back(wrong)
    assert refused.status_code == 400
    assert refused.json()["blocked_by_run_id"] == right
    assert_same_figures(home, other)


@pytest.mark.parametrize(
    "stop",
    ["before the recompute", "during the recompute", "before publishing", "while publishing"],
)
def test_6_a_stop_anywhere_is_finished_after_a_restart(
    home: Household, other: Household, monkeypatch: pytest.MonkeyPatch, stop: str
) -> None:
    home.imported(FIRST)
    second = home.imported(SECOND)
    home.imported(THIRD)
    other.imported(FIRST)
    other.imported(THIRD)
    other.restart()

    target: tuple = {
        "before the recompute": (settling, "recompute_transactions"),
        "during the recompute": (settling, "write_import_mark"),
        "before publishing": (settling, "publish_account_figures"),
        "while publishing": (DuckPublicationStore, "replace_rows"),
    }[stop]
    # No background thread: the process is gone.
    monkeypatch.setattr("apps.api.import_changes.ImportChanges._continue_later", lambda self: None)
    if stop == "while publishing":
        original, calls = DuckPublicationStore.replace_rows, []

        def third_fails(*args, **kwargs):
            calls.append(1)
            if len(calls) == 3:
                raise RuntimeError("killed")
            return original(*args, **kwargs)

        monkeypatch.setattr(DuckPublicationStore, "replace_rows", third_fails)
    else:
        _fail_once(monkeypatch, *target, RuntimeError("killed"))
    response = home.take_back(second)
    assert response.status_code == 200
    assert response.json()["figures_updated"] is False
    home.restart()
    assert_same_figures(home, other)


def test_7_the_same_request_twice_is_one_change(home: Household) -> None:
    run = home.imported(FIRST)
    first = home.take_back(run, request_id="click")
    again = home.take_back(run, request_id="click")
    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json() == again.json()
    assert [change["action"] for change in home.run(run)["changes"]] == ["imported", "taken_back"]
    home.bring_back(run)
    assert home.take_back(run, request_id="click").status_code == 409  # Too old by now.
    home.take_back(run)
    late = home.take_back(run)
    assert (late.status_code, late.json()["detail"]) == (409, "This was already changed.")


def test_7_two_requests_at_once_end_as_if_in_turn(tmp_path: Path) -> None:
    for attempt in range(3):
        home, other = Household(tmp_path / f"h{attempt}"), Household(tmp_path / f"o{attempt}")
        for household in (home, other):
            household.imported(FIRST)
        run = home.imported(SECOND)
        threads = [
            threading.Thread(target=call, args=(run,)) for call in (home.take_back, home.bring_back)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if not home.run(run)["taken_back"]:
            other.imported(SECOND)
        assert_same_figures(home, other)


def test_8_taken_back_while_it_is_still_importing(
    home: Household, other: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    home.imported(FIRST)
    other.imported(FIRST)
    original = TransformationService.load_transactions

    def taken_back_first(self, rows, **kwargs):
        # The rows are read, and somebody takes the import back before the lock.
        monkeypatch.setattr(TransformationService, "load_transactions", original)
        assert Household.take_back(second_client, kwargs["run_id"]).status_code == 200
        return original(self, rows, **kwargs)

    second_client = Household.__new__(Household)
    second_client.client = home.install.client()
    monkeypatch.setattr(TransformationService, "load_transactions", taken_back_first)
    response = home.upload(SECOND)
    assert response.json()["promotion"]["skip_reason"] == "this import was taken back"
    run = response.json()["run"]["run_id"]
    assert_same_figures(home, other)

    home.restart()
    retried = home.client.post(f"/runs/{run}/retry")
    assert retried.status_code == 409
    assert "Bring it back" in retried.json()["detail"]
    assert home.run(run)["awaiting_reports"] is False
    assert_same_figures(home, other)

    # Bringing it back loads the rows that were never loaded.
    assert home.bring_back(run).status_code == 200
    other.imported(SECOND)
    assert_same_figures(home, other)


def test_8_a_saved_import_that_was_taken_back_does_not_arrive_later(
    home: Household, other: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    for household in (home, other):
        household.imported(FIRST)
    busy = WarehouseBusyError("warehouse.duckdb", 4, RuntimeError("locked"))
    _fail_once(monkeypatch, TransformationService, "load_transactions", busy)
    run = home.upload(SECOND).json()["run"]["run_id"]
    assert home.run(run)["awaiting_reports"] is True
    assert home.take_back(run).status_code == 200
    assert home.run(run)["awaiting_reports"] is False
    home.restart()
    assert_same_figures(home, other)


def test_9_a_watched_folder_does_not_import_it_again(home: Household) -> None:
    run = home.imported(FIRST)
    home.take_back(run)
    inbox = home.root / "inbox"
    inbox.mkdir()
    (inbox / "again.csv").write_bytes(FIRST)
    from packages.domains.finance.pipelines.account_transaction_service import (
        AccountTransactionService,
    )
    runs = RunMetadataRepository(home.root / "runs.db")
    service = AccountTransactionService(home.root / "landing", runs)
    result = service.process_inbox(inbox, home.root / "processed", home.root / "failed")
    assert (result.processed_files, result.rejected_files) == (0, 1)
    [skipped] = [entry for entry in runs.list_runs() if entry.source_name == "folder-watch"]
    assert skipped.issues[0].code == "taken_back_file"
    assert home.run(skipped.run_id)["blocked_by_run_id"] == run
    # A person may.
    assert home.upload(FIRST).status_code == 201


def test_10_an_import_without_a_change_record_can_be_taken_back(
    home: Household, other: Household
) -> None:
    import sqlite3

    home.imported(FIRST)
    second = home.imported(SECOND)
    # As v0.2.3 left it: no change records and no marks.
    with sqlite3.connect(home.root / "runs.db") as connection:
        connection.execute("DROP TABLE change_record")
    home.install.warehouse.execute("DROP TABLE import_taken_back")
    home.install.warehouse.execute("DROP TABLE import_change_mark")
    home.restart()
    assert home.run(second)["changes"] == []
    assert home.take_back(second).status_code == 200
    other.imported(FIRST)
    assert_same_figures(home, other)


def test_any_of_four_accounts_can_be_taken_back_and_returned(tmp_path: Path) -> None:
    from tests.test_overlapping_file_kinds import op_export

    files = [
        (op_export("2026-01-02", "2026-01-15"), "Current"),
        (op_export("2026-01-03", "2026-02-11"), "Joint"),
        (op_export("2026-01-04"), "Savings"),
        (csv(("2026-01-02", "Card", "Shop", "-9.00"), ("2026-02-03", "Card", "Shop", "-4.00")), None),
    ]
    everything = Household(tmp_path / "all")
    runs = [everything.imported(source, account=account) for source, account in files]
    untouched = everything.published()
    for out, run in enumerate(runs):
        rest = Household(tmp_path / f"without-{out}")
        for number, (source, account) in enumerate(files):
            if number != out:
                rest.imported(source, account=account)
        assert everything.take_back(run).status_code == 200
        assert_same_figures(everything, rest)
        back = everything.bring_back(run)
        assert back.status_code == 200, back.text
        assert everything.published() == untouched


def test_11_the_preview_is_exact_and_changes_nothing(home: Household) -> None:
    home.imported(FIRST)
    second = home.imported(SECOND)
    home.imported(THIRD)
    before = (home.published(), home.warehouse())
    preview = home.client.get(f"/runs/{second}/take-back").json()
    assert (home.published(), home.warehouse()) == before
    assert home.run(second)["taken_back"] is False
    # Two Power payments leave; Cafe is in the third file too.
    assert (preview["file_name"], preview["rows_unchanged"]) == ("export.csv", 1)
    old = _months(home)
    home.take_back(second)
    new = _months(home)
    assert preview["rows_changed"] == sum(before[1]["fact_transaction_current"].values()) - sum(
        home.warehouse()["fact_transaction_current"].values()
    )
    assert {
        month["month"]: (month["expense_before"], month["expense_after"])
        for month in preview["months"]
    } == {
        month: (old.get(month, "0"), new.get(month, "0"))
        for month in old.keys() | new.keys()
        if old.get(month) != new.get(month)
    }


def _months(home: Household) -> dict[str, str]:
    rows = home.client.get("/reports/monthly-cashflow").json()["rows"]
    return {row["booking_month"]: str(row["expense"]) for row in rows}


def test_12_who_and_when_are_kept_and_shown(home: Household) -> None:
    run = home.imported(FIRST)
    home.take_back(run, reason="wrong account")
    shown = home.run(run)
    assert shown["taken_back"] and shown["can_bring_back"] and not shown["can_take_back"]
    imported, taken_back = shown["changes"]
    assert imported["actor"] == taken_back["actor"] == "not signed in"
    assert taken_back["reason"] == "wrong account"
    assert taken_back["at"] >= imported["at"]
    [listed] = home.client.get("/runs").json()["runs"]
    assert listed["taken_back"] is True
    newest, oldest = home.client.get("/runs/changes").json()["entries"]
    assert (newest["action"], newest["can_bring_back"]) == ("taken_back", True)
    assert (oldest["action"], oldest["can_bring_back"]) == ("imported", False)


def test_other_kinds_say_that_they_cannot_be_taken_back_yet(home: Household) -> None:
    from tests.test_saved_uploads import FIXTURES

    content = (FIXTURES / "utility_usage_source.csv").read_bytes()
    landed = LandingService(
        blob_store=FilesystemBlobStore(home.root / "landing"),
        metadata_repository=RunMetadataRepository(home.root / "runs.db"),
    ).ingest_csv_bytes(
        content,
        "usage.csv",
        "test",
        DatasetContract(
            "utility_usage",
            tuple(
                ColumnContract(name, ColumnType.STRING, required=False)
                for name in content.decode().splitlines()[0].split(",")
            ),
        ),
    )
    run = landed.run_id
    assert home.run(run)["can_take_back"] is False
    response = home.take_back(run)
    assert response.status_code == 409
    assert response.json()["detail"] == "This kind of import can't be taken back yet."


def _file(rng: random.Random) -> bytes:
    """A stretch of one history, so that files overlap; some rows are twice in it."""
    start = rng.randrange(30)
    rows = []
    for number in range(start, start + rng.randrange(2, 9)):
        fixed = random.Random(number)
        row = (
            f"2026-0{1 + number // 28}-{1 + number % 28:02d}",
            fixed.choice(["Joint", "Current"]),
            fixed.choice(["Grocer", "Cafe", "Power"]),
            f"{fixed.uniform(-90, 60):.2f}",
            rng.choice(["", "note"]),
        )
        rows += [row] * (2 if rng.random() < 0.15 else 1)
    return csv(*rows)


def _export(rng: random.Random) -> tuple[bytes, str]:
    from tests.test_overlapping_file_kinds import op_export

    start = rng.randrange(1, 12)
    days = [f"2026-05-{day:02d}" for day in range(start, start + rng.randrange(1, 6))]
    return op_export(*days), "Bank"


@pytest.mark.parametrize("chunk", [0, *(pytest.param(n, marks=pytest.mark.slow) for n in (1, 2, 3))])
def test_3_random_sequences_equal_only_what_counts(tmp_path: Path, chunk: int) -> None:
    for seed in range(chunk * 25, (chunk + 1) * 25):
        rng = random.Random(seed)
        home = Household(tmp_path / f"home-{seed}")
        imports: dict[str, tuple[bytes, str | None]] = {}
        out: set[str] = set()
        for step in range(rng.randrange(4, 9)):
            action = rng.choice(["import", "import", "take", "back", "repeat"])
            if action == "import" or not imports:
                source, account = _export(rng) if rng.random() < 0.3 else (_file(rng), None)
                response = home.upload(source, account=account)
                if response.status_code == 201:
                    imports[response.json()["run"]["run_id"]] = (source, account)
            elif action in {"take", "repeat"}:
                run = rng.choice(list(imports))
                home.take_back(run, request_id=f"step-{step}")
                if action == "repeat":
                    home.take_back(run, request_id=f"step-{step}")
                out.add(run)
            else:
                run = rng.choice(list(imports))
                if home.bring_back(run).status_code == 200:
                    out.discard(run)
        if out == imports.keys():
            # An install that never published has no tables to compare with.
            assert not home.published().get("mart_monthly_cashflow")
            assert not home.warehouse()["fact_transaction_current"]
            continue
        only = Household(tmp_path / f"only-{seed}")
        for run, (source, account) in imports.items():
            if run not in out:
                only.imported(source, account=account)
        assert_same_figures(home, only)


def _transfer(reference: str, amount: str) -> bytes:
    from tests.test_overlapping_file_kinds import SOURCE

    header = SOURCE.split(b"\n", 1)[0] + b"\n"
    day = "2026-01-10"
    return header + (
        f"{day};{day};{amount};162;TILISIIRTO;Own name;;;r;;{reference}\n".encode()
    )


def test_a_transfer_counts_again_while_one_side_is_out(tmp_path: Path) -> None:
    sides = [(_transfer("20260110/SYN/T", "-50,00"), "Joint"), (_transfer("20260110/SYN/T", "50,00"), "Savings")]
    home = Household(tmp_path / "home")
    first, _ = [home.imported(source, account=account) for source, account in sides]
    linked = home.published()
    assert sum(linked["mart_own_account_transfers"].values()) == 1
    assert home.take_back(first).status_code == 200
    only = Household(tmp_path / "only")
    only.imported(sides[1][0], account="Savings")
    assert_same_figures(home, only)
    assert _expenses_and_income(home) == [("0.0000", "50.0000")]
    assert home.bring_back(first).status_code == 200
    assert home.published() == linked


def _expenses_and_income(home: Household) -> list[tuple[str, str]]:
    rows = home.client.get("/reports/monthly-cashflow").json()["rows"]
    return [(str(row["expense"]), str(row["income"])) for row in rows]


@pytest.mark.parametrize(
    ("kind", "says_so"),
    [("account", False), ("subscriptions", False), ("contract_prices", False), ("budgets", False), ("loans", False)],
)
def test_the_preview_warns_only_about_what_cannot_be_taken_back(
    home: Household, kind: str, says_so: bool
) -> None:
    from tests.test_saved_uploads import FIXTURES, UPLOADS

    path, fixture = {
        "account": ("/upload/account-transactions", UPLOADS["account"][1]),
        "subscriptions": ("/upload/subscriptions", UPLOADS["subscriptions"][1]),
        "contract_prices": ("/upload/contract-prices", UPLOADS["contract_prices"][1]),
        "budgets": ("/upload/budgets", "budgets_valid.csv"),
        "loans": ("/upload/loan-repayments", "loan_repayments_valid.csv"),
    }[kind]
    source = (FIXTURES / fixture).read_bytes()
    for route, key in (("/ingest/dry-run", "preview"), ("/ingest/detect-source", "detection")):
        response = home.client.post(
            route, data={"upload_path": path}, files={"file": (fixture, source, "text/csv")}
        )
        notice = response.json()[key]["take_back_notice"]
        assert bool(notice) is says_so, (route, notice)
        if says_so:
            assert "can't be taken back yet" in notice
    assert home.client.get("/runs").json()["runs"] == []  # Nothing was loaded.
