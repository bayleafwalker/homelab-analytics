"""Faults a review of taking files back found. All data is synthetic."""

from __future__ import annotations

import functools
import threading
from pathlib import Path

import pytest

from packages.pipelines import imported_files, promotion_registry, runs_in_force
from packages.pipelines.csv_validation import ColumnContract, ColumnType, DatasetContract
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.reporting_snapshots import SNAPSHOT_TABLE, PublicationSnapshotStore
from packages.pipelines.snapshot_history import SNAPSHOT_CAPTURE_TABLE
from packages.storage.blob import FilesystemBlobStore
from packages.storage.landing_service import LandingService
from packages.storage.run_metadata import RunMetadataRepository
from tests.take_back_files_support import HEADERS, KINDS, imported, row, source, upload
from tests.take_back_support import Household, _rows, csv
from tests.test_attention_record_api import DuckPublicationStore
from tests.test_saved_uploads import _fail_once

MART = "mart_household_overview"


@pytest.fixture
def home(tmp_path: Path) -> Household:
    return Household(tmp_path / "home")


_PUBLISHED_BY = {
    "account": "mart_monthly_cashflow",
    "subscriptions": "mart_subscription_summary",
    "contract_prices": "mart_contract_price_current",
    "budgets": "rpt_current_dim_budget",
    "loans": "mart_loan_overview",
}
_ACCOUNT = (
    csv(("2026-01-05", "Joint", "Grocer", "-40.00")),
    csv(("2026-01-06", "Joint", "Shop", "-7.00"), ("2026-02-06", "Joint", "Shop", "-8.00")),
)


@pytest.mark.parametrize("kind", _PUBLISHED_BY)
def test_an_import_finishing_while_another_publishes_is_published(
    home: Household, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    def load(household: Household, number: int) -> None:
        if kind == "account":
            household.imported(_ACCOUNT[number], f"{number}.csv")
        else:
            imported(household, kind, source(kind, 1 + 2 * number), f"{number}.csv")

    # Something published already, so that the tables exist.
    if kind == "account":
        home.imported(csv(("2026-01-01", "Joint", "Kiosk", "-1.00")))
    else:
        imported(home, kind, source(kind, 0))
    other = Household.__new__(Household)
    other.install, other.client = home.install, home.install.client()
    table = _PUBLISHED_BY[kind]
    original = DuckPublicationStore.replace_rows

    def while_writing(self, name, columns, rows):
        if name == table:
            monkeypatch.setattr(DuckPublicationStore, "replace_rows", original)
            load(other, 1)  # The rows here were read before this one.
        return original(self, name, columns, rows)

    monkeypatch.setattr(DuckPublicationStore, "replace_rows", while_writing)
    load(home, 0)

    query = f"SELECT * FROM {table}"
    assert _rows(home.install.published.store, query) == _rows(home.install.warehouse, query)


def _months(store) -> list[str]:
    return [
        month
        for (month,) in store.fetchall(
            f"SELECT DISTINCT reference_month FROM {SNAPSHOT_TABLE} ORDER BY 1"
        )
    ]


def _monthly(home: Household, month: int) -> str:
    return home.imported(
        csv((f"2026-{month:02d}-05", "Joint", "Shop", f"-{10 * month}.00")), f"{month}.csv"
    )


def _forget_past_months(home: Household, newest: str) -> None:
    """A warehouse restored from before the published copy's past months."""
    for table in (SNAPSHOT_TABLE, SNAPSHOT_CAPTURE_TABLE):
        home.install.warehouse.execute(
            f"DELETE FROM {table} WHERE reference_month < ?", [newest]
        )


@pytest.mark.parametrize("stopped", [False, True])
def test_months_only_the_published_copy_has_are_never_lost(
    home: Household, monkeypatch: pytest.MonkeyPatch, stopped: bool
) -> None:
    runs = [_monthly(home, month) for month in (1, 2, 3)]
    _forget_past_months(home, "2026-03")
    if stopped:  # After the warehouse, before the published copy.
        original = PublicationSnapshotStore.show

        def stop(self, *args, **kwargs):
            if self._p == "%s":
                monkeypatch.setattr(PublicationSnapshotStore, "show", original)
                raise RuntimeError("stopped")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(PublicationSnapshotStore, "show", stop)
        # No background thread: the process is gone.
        monkeypatch.setattr(
            "apps.api.import_changes.ImportChanges._continue_later", lambda self: None
        )

    assert home.take_back(runs[2]).status_code == 200
    if stopped:
        home.restart()
    assert _months(home.install.published.store) == ["2026-01", "2026-02"]
    assert home.bring_back(runs[2]).status_code == 200
    assert _months(home.install.published.store) == ["2026-01", "2026-02", "2026-03"]


def test_a_capture_replaced_by_an_import_is_kept_first(home: Household) -> None:
    _monthly(home, 1)
    query = f"SELECT captured_at FROM {{}} WHERE publication_key = '{MART}'"
    [(before,)] = home.install.published.store.fetchall(query.format(SNAPSHOT_TABLE))
    _forget_past_months(home, "2026-02")

    home.imported(csv(("2026-01-09", "Joint", "Kiosk", "-2.00")), "more.csv")

    history = home.install.warehouse.fetchall(query.format(SNAPSHOT_CAPTURE_TABLE))
    assert (before,) in history


def _left_by_an_earlier_release(
    home: Household, monkeypatch: pytest.MonkeyPatch, kind: str, *rows: str
) -> str:
    """A file that passed the upload then, and failed every import with a 500."""
    with monkeypatch.context() as earlier:
        for module in (imported_files, promotion_registry):
            earlier.setattr(module, "refusal", lambda *args: None, raising=False)

        def fail(*args, **kwargs):
            raise RuntimeError("500")

        earlier.setattr(promotion_registry, "load_imported_file", fail)
        assert upload(home, kind, source(kind, *rows)).status_code == 500
    return str(home.client.get("/runs").json()["runs"][0]["run_id"])


_BAD_ROWS = {
    "contradiction": ((1, (1, 5)), "two different things"),
    "nan": (("Food,food,monthly,nan,EUR,2026-12,",), "cannot be stored"),
    "huge": (("Food,food,monthly,1e30,EUR,2026-12,",), "cannot be stored"),
}


@pytest.mark.parametrize("bad", _BAD_ROWS)
def test_a_saved_file_that_can_never_count_says_so(
    home: Household, monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    rows, why = _BAD_ROWS[bad]
    run = _left_by_an_earlier_release(
        home,
        monkeypatch,
        "budgets",
        *(row("budgets", *((r,) if isinstance(r, int) else r)) if not isinstance(r, str) else r
          for r in rows),
    )

    retried = home.client.post(f"/runs/{run}/retry")
    assert retried.status_code == 201, retried.text
    assert why in retried.json()["promotion"]["skip_reason"]

    def says_so() -> None:
        outcome = home.run(run)["file_outcome"]
        assert outcome["counts_nothing"] and why in outcome["messages"][0]
        [entry] = home.client.get("/runs/changes").json()["entries"]
        assert "None of this file's rows count" in entry["note"] and why in entry["note"]

    says_so()
    home.restart()
    says_so()
    assert home.take_back(run).status_code == 200
    for response in (home.client.get(f"/runs/{run}/bring-back"), home.bring_back(run)):
        assert response.status_code == 400, response.text
        assert why in response.text
    imported(home, "budgets", source("budgets", 2), "next.csv")


_HUGE = {
    "subscriptions": "Service,Provider,monthly,1e30,EUR,2026-01-01,",
    "contract_prices": "Contract,Provider,electricity,energy,monthly,nan,EUR,kWh,2026-01-01,",
    "budgets": "Food,food,monthly,Infinity,EUR,2026-12,",
    "loans": (
        "loan-1,Loan,Bank,personal,1e30,0.03,48,2025-01-01,monthly,2026-01-01,200,150,50,,EUR"
    ),
}


@pytest.mark.parametrize("kind", _HUGE)
def test_a_number_that_cannot_be_stored_is_refused_at_upload(home: Household, kind: str) -> None:
    response = upload(home, kind, source(kind, _HUGE[kind]))

    assert response.status_code == 400, response.text
    assert "cannot be stored, on row 2" in response.text
    assert home.warehouse() == Household(home.root / "empty").warehouse()


_AS_OF = (
    "affordability-ratios",
    "recurring-cost-baseline",
    "household-overview",
)


def _taken_back_files(home: Household, month: str) -> dict[str, list[str]]:
    found = {}
    for report in _AS_OF:
        body = home.client.get(f"/reports/{report}", params={"as_of": month}).json()
        assert body["as_of_status"] == "snapshot", body
        found[report] = body["snapshot"]["taken_back_files"]
    return found


@pytest.mark.parametrize("retaken", ["brought back", "left out"])
def test_a_month_that_keeps_a_taken_back_file_says_which(home: Household, retaken: str) -> None:
    mistake = home.imported(
        csv(("2026-01-05", "Joint", "Shop", "-99.00")), "mistake.csv"
    )
    _monthly(home, 2)
    assert set(map(tuple, _taken_back_files(home, "2026-01").values())) == {()}

    assert home.take_back(mistake).status_code == 200
    # January was only ever the newest with the mistake in: it keeps its figures.
    assert _taken_back_files(home, "2026-01") == {report: ["mistake.csv"] for report in _AS_OF}

    if retaken == "brought back":
        assert home.bring_back(mistake).status_code == 200
        assert set(map(tuple, _taken_back_files(home, "2026-01").values())) == {()}


def _ratios(home: Household) -> set[str]:
    body = home.client.get("/reports/affordability-ratios").json()
    return {row["ratio_name"] for row in body["rows"]}


def test_no_loans_imported_is_not_shown_as_no_debt(home: Household) -> None:
    home.imported(csv(("2026-01-05", "Joint", "Employer", "3000.00")))
    assert _ratios(home) == {"housing_to_income", "total_cost_to_income"}

    loan = imported(home, "loans", source("loans", 0))
    assert "debt_service_ratio" in _ratios(home)

    assert home.take_back(loan).status_code == 200
    assert _ratios(home) == {"housing_to_income", "total_cost_to_income"}


@pytest.mark.parametrize("kind", KINDS)
def test_the_same_file_uploaded_twice_at_once_lands_once(
    home: Household, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    content = source(kind, 1)
    original = runs_in_force.find_run_in_force
    second: list[bool] = []
    done = threading.Event()

    def after_the_check(repository, sha256, dataset_name):
        found = original(repository, sha256, dataset_name)
        monkeypatch.setattr(runs_in_force, "find_run_in_force", original)

        def upload_from_another_process() -> None:
            # Landing only: the warehouse here is one connection for all.
            landed = LandingService(
                blob_store=FilesystemBlobStore(home.root / "landing"),
                metadata_repository=RunMetadataRepository(home.root / "runs.db"),
            ).ingest_csv_bytes(
                content,
                "second.csv",
                "test",
                DatasetContract(
                    dataset_name,
                    tuple(
                        ColumnContract(name, ColumnType.STRING, required=False)
                        for name in HEADERS[kind].split(",")
                    ),
                ),
            )
            second.append(landed.validation.passed)
            done.set()

        threading.Thread(target=upload_from_another_process).start()
        # It has to wait until this one is recorded.
        done.wait(timeout=3)
        return found

    monkeypatch.setattr(runs_in_force, "find_run_in_force", after_the_check)

    assert upload(home, kind, content, "first.csv").status_code == 201

    assert done.wait(timeout=30)
    assert second == [False]


def test_a_stop_between_keeping_and_rebuilding_leaves_nothing_loaded(
    home: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = source("budgets", 1)
    _fail_once(monkeypatch, imported_files, "rebuild_imported_files", RuntimeError("stopped"))
    assert upload(home, "budgets", content).status_code == 500
    run = home.client.get("/runs").json()["runs"][0]["run_id"]

    assert home.client.post(f"/runs/{run}/retry").status_code == 201

    [(count,)] = home.install.warehouse.fetchall("SELECT count(*) FROM fact_budget_target")
    assert count == 1


def test_bringing_a_file_back_restores_the_capture_made_with_it(home: Household) -> None:
    def january() -> str:
        [(captured,)] = home.install.published.store.fetchall(
            f"SELECT captured_at FROM {SNAPSHOT_TABLE} "
            f"WHERE publication_key = '{MART}' AND reference_month = '2026-01'"
        )
        return str(captured)

    _monthly(home, 1)
    first = january()
    later = _monthly(home, 2)
    assert home.take_back(later).status_code == 200  # January is captured again.
    assert home.bring_back(later).status_code == 200

    assert january() == first


def test_an_overdraft_alone_is_not_a_debt_overview(home: Household) -> None:
    home.imported(csv(("2026-01-05", "Card", "Shop", "-99.00")))
    loan = imported(home, "loans", source("loans", 0))
    debts = "SELECT debt_type FROM mart_debt_overview ORDER BY 1"
    assert ("account_credit",) in home.install.published.store.fetchall(debts)

    assert home.take_back(loan).status_code == 200

    assert home.install.published.store.fetchall(debts) == []
    assert home.install.warehouse.fetchall(debts) == []


def test_taking_back_keeps_no_more_months_than_retention_allows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        ReportingService,
        "__init__",
        functools.partialmethod(ReportingService.__init__, snapshot_retention_months=2),
    )
    home = Household(tmp_path / "home")
    runs = [_monthly(home, month) for month in (1, 2, 3, 4)]

    assert home.take_back(runs[3]).status_code == 200

    for store in (home.install.warehouse, home.install.published.store):
        assert _months(store) == ["2026-02", "2026-03"]
