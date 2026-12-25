"""Earlier releases, stops and configured imports. All data is synthetic."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from packages.domains.finance.pipelines.loan_models import (
    DIM_LOAN,
    FACT_LOAN_REPAYMENT_TABLE,
    loan_repayment_id,
)
from packages.pipelines import import_changes as settling
from packages.pipelines.csv_validation import ColumnContract, ColumnType, DatasetContract
from packages.pipelines.transformation_service import TransformationService
from packages.pipelines.warehouse_upgrade import run_warehouse_upgrade
from packages.shared.settings import AppSettings
from packages.storage.blob import FilesystemBlobStore
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.ingestion_config import (
    ColumnMappingCreate,
    ColumnMappingRule,
    DatasetColumnConfig,
    DatasetContractConfigCreate,
    IngestionConfigRepository,
    SourceAssetCreate,
    SourceSystemCreate,
)
from packages.storage.landing_service import LandingService
from packages.storage.run_metadata import RunMetadataRepository
from tests.take_back_files_support import HEADERS, KINDS, imported, row, source, upload
from tests.take_back_support import Household, assert_same_figures, csv
from tests.test_attention_record_api import DuckPublicationStore
from tests.test_saved_uploads import _fail_once


@pytest.fixture()
def home(tmp_path: Path) -> Household:
    return Household(tmp_path / "home")


@pytest.fixture()
def other(tmp_path: Path) -> Household:
    return Household(tmp_path / "other")


def _as_an_earlier_release_left_it(home: Household) -> None:
    """Facts and versions with their run ids, and nothing kept per import."""
    for table in ("imported_file_run", "imported_file_row", "imported_file_kept"):
        home.install.warehouse.execute(f"DROP TABLE {table}")
    home.install.warehouse.execute("DELETE FROM transformation_audit")
    home.restart()


@pytest.mark.parametrize("kind", KINDS)
def test_an_import_of_an_earlier_release_can_be_taken_back(
    home: Household, other: Household, kind: str
) -> None:
    first = imported(home, kind, source(kind, 1, 2))
    imported(home, kind, source(kind, 3, 4))
    both = home.warehouse()
    _as_an_earlier_release_left_it(home)

    assert home.run(first)["can_take_back"] is True
    response = home.take_back(first)
    assert response.json()["figures_updated"] is True, response.text
    imported(other, kind, source(kind, 3, 4))
    assert_same_figures(home, other)
    assert home.bring_back(first).status_code == 200
    assert home.warehouse() == both


@pytest.mark.parametrize("kind", KINDS)
def test_emptied_tables_are_read_again_even_for_a_file_whose_rows_were_replaced(
    home: Household, other: Household, kind: str
) -> None:
    imported(home, kind, source(kind, 1, 2))
    second = imported(home, kind, source(kind, (1, 1), (2, 1)))
    for table in ("imported_file_run", "imported_file_row"):
        home.install.warehouse.execute(f"DELETE FROM {table}")

    assert home.take_back(second).status_code == 200
    imported(other, kind, source(kind, 1, 2))
    assert_same_figures(home, other)


@pytest.mark.parametrize("kind", KINDS)
def test_a_file_that_cannot_be_read_keeps_its_rows(
    home: Household, other: Household, kind: str
) -> None:
    old = imported(home, kind, source(kind, 1, 2), "old.csv")
    before = home.warehouse()
    _as_an_earlier_release_left_it(home)
    [kept] = list((home.root / "landing").rglob("old.csv"))
    content = kept.read_bytes()
    kept.unlink()

    newer = imported(home, kind, source(kind, (1, 1), 3))
    assert home.take_back(newer).status_code == 200
    assert home.warehouse() == before

    assert home.take_back(old).status_code == 200
    assert not home.warehouse()["fact_loan_repayment" if kind == "loans" else _fact(kind)]
    assert home.bring_back(old).status_code == 200
    assert home.warehouse() == before
    kept.write_bytes(content)
    home.restart()
    assert home.take_back(old).status_code == 409 or home.warehouse() != before


def _fact(kind: str) -> str:
    return {
        "subscriptions": "fact_subscription_charge",
        "contract_prices": "fact_contract_price",
        "budgets": "fact_budget_target",
        "loans": "fact_loan_repayment",
    }[kind]


def _damaged_loan(home: Household) -> str:
    """What v0.2.3 left after a file without the loan's details."""
    content = b"loan_id,repayment_date,payment_amount,currency\nloan-0,2026-02-01,200,EUR\n"
    landing = LandingService(
        blob_store=FilesystemBlobStore(home.root / "landing"),
        metadata_repository=RunMetadataRepository(home.root / "runs.db"),
    )
    run_id = landing.ingest_csv_bytes(
        content,
        "four-columns.csv",
        "old",
        DatasetContract(
            "loan_repayments",
            tuple(
                ColumnContract(name, ColumnType.STRING)
                for name in ("loan_id", "repayment_date", "payment_amount", "currency")
            ),
        ),
    ).run_id
    store = home.install.warehouse
    blank = {column.name: None for column in DIM_LOAN.attribute_columns}
    store.upsert_dimension_rows(
        DIM_LOAN, [{**blank, "loan_id": "loan-0", "currency": "EUR"}], source_run_id=run_id
    )
    store.insert_rows(
        FACT_LOAN_REPAYMENT_TABLE,
        [
            {
                "repayment_id": loan_repayment_id("loan-0", "2026-02-01"),
                "loan_id": "loan-0",
                "repayment_date": "2026-02-01",
                "repayment_month": "2026-02",
                "payment_amount": "200",
                "currency": "EUR",
                "run_id": run_id,
            }
        ],
    )
    return run_id


def _payments(home: Household) -> list[tuple[str, Decimal]]:
    return [
        (str(day), amount)
        for day, amount in home.install.warehouse.fetchall(
            "SELECT repayment_date, payment_amount FROM fact_loan_repayment ORDER BY 1"
        )
    ]


def test_a_damaged_loan_is_repaired_and_both_imports_can_be_taken_back(home: Household) -> None:
    damaged = _damaged_loan(home)
    home.restart()
    february = row("loans", 0, 1).replace("2026-01-01", "2026-02-01")
    complete = imported(home, "loans", source("loans", february, (2, 1)))
    repaired = [("2026-02-01", Decimal(201)), ("2026-03-01", Decimal(203))]
    assert _payments(home) == repaired

    assert home.take_back(complete).status_code == 200
    assert _payments(home) == [("2026-02-01", Decimal(200))]
    assert home.take_back(damaged).status_code == 200
    assert _payments(home) == []
    assert home.bring_back(complete).status_code == 200
    assert _payments(home) == repaired


@pytest.mark.parametrize("kind", KINDS)
def test_a_run_stuck_on_a_repeated_row_is_finished_by_one_retry(
    home: Household, other: Household, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    imported(home, kind, source(kind, 1, 2))
    _fail_once(monkeypatch, TransformationService, "load_imported_file", RuntimeError("old 500"))
    assert upload(home, kind, source(kind, 2, 3)).status_code == 500
    run = home.client.get("/runs").json()["runs"][0]["run_id"]
    assert home.run(run)["awaiting_reports"] is True

    assert home.client.post(f"/runs/{run}/retry").status_code == 201
    assert home.run(run)["awaiting_reports"] is False
    imported(other, kind, source(kind, 1, 2, 3))
    assert home.warehouse()[_fact(kind)] == other.warehouse()[_fact(kind)]


@pytest.mark.parametrize(
    "stop",
    ["after the record", "inside the rebuild", "before publishing", "while publishing"],
)
@pytest.mark.parametrize("kind", KINDS)
def test_a_stop_anywhere_is_finished_after_a_restart(
    home: Household, other: Household, monkeypatch: pytest.MonkeyPatch, kind: str, stop: str
) -> None:
    for household in (home, other):
        household.imported(csv(("2026-01-05", "Joint", "Grocer", "-40.00")))
        imported(household, kind, source(kind, 1, 2))
    second = imported(home, kind, source(kind, (2, 1), 3))
    other.restart()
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
        target = {
            "after the record": (settling, "recompute_transactions"),
            "inside the rebuild": (DuckDBStore, "upsert_dimension_rows"),
            "before publishing": (settling, "publish_account_figures"),
        }[stop]
        _fail_once(monkeypatch, *target, RuntimeError("killed"))
    response = home.take_back(second)
    assert response.status_code == 200, response.text
    assert response.json()["figures_updated"] is False
    home.restart()
    assert_same_figures(home, other)


@pytest.mark.parametrize("kind", KINDS)
def test_taken_back_while_it_is_still_importing(
    home: Household, other: Household, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    for household in (home, other):
        imported(household, kind, source(kind, 1, 2))
    original = TransformationService.load_imported_file
    second_client = Household.__new__(Household)
    second_client.client = home.install.client()

    def taken_back_first(self, rows, **kwargs):
        monkeypatch.setattr(TransformationService, "load_imported_file", original)
        assert second_client.take_back(kwargs["run"].run_id).status_code == 200
        return original(self, rows, **kwargs)

    monkeypatch.setattr(TransformationService, "load_imported_file", taken_back_first)
    response = upload(home, kind, source(kind, (2, 1), 3))
    assert response.json()["promotion"]["skip_reason"] == "this import was taken back"
    run = response.json()["run"]["run_id"]
    assert home.warehouse() == other.warehouse()
    home.restart()
    assert home.client.post(f"/runs/{run}/retry").status_code == 409
    assert home.warehouse() == other.warehouse()

    assert home.bring_back(run).status_code == 200
    imported(other, kind, source(kind, (2, 1), 3))
    assert_same_figures(home, other)


def test_bring_back_is_refused_only_while_the_same_file_counts(home: Household) -> None:
    content = source("budgets", 1, 2)
    first = imported(home, "budgets", content, "budget.csv")
    home.take_back(first)
    second = imported(home, "budgets", content, "again.csv")
    for response in (home.client.get(f"/runs/{first}/bring-back"), home.bring_back(first)):
        assert response.status_code == 400, response.text
        assert response.json()["blocked_by_run_id"] == second
        assert "again.csv" in response.json()["detail"]
    home.take_back(second)
    assert home.bring_back(first).status_code == 200


def _configured_budgets(home: Household) -> None:
    config = IngestionConfigRepository(home.root / "config.db")
    config.create_source_system(
        SourceSystemCreate("planner", "Planner", "file-drop", "filesystem", "manual")
    )
    names = HEADERS["budgets"].split(",")
    config.create_dataset_contract(
        DatasetContractConfigCreate(
            dataset_contract_id="plan_v1",
            dataset_name="household_plan",
            version=1,
            allow_extra_columns=False,
            columns=tuple(
                DatasetColumnConfig(name, ColumnType.STRING, required=name != "effective_to")
                for name in names
            ),
        )
    )
    config.create_column_mapping(
        ColumnMappingCreate(
            column_mapping_id="plan_map",
            source_system_id="planner",
            dataset_contract_id="plan_v1",
            version=1,
            rules=tuple(ColumnMappingRule(name, source_column=f"my_{name}") for name in names),
        )
    )
    config.create_source_asset(
        SourceAssetCreate(
            source_asset_id="plan",
            source_system_id="planner",
            dataset_contract_id="plan_v1",
            column_mapping_id="plan_map",
            transformation_package_id="builtin_budgets",
            name="Plan",
            asset_type="dataset",
        )
    )


def test_a_configured_import_is_taken_back_the_same_way(home: Household, other: Household) -> None:
    for household in (home, other):
        _configured_budgets(household)
        imported(household, "budgets", source("budgets", 1, 2))
    mine = ",".join(f"my_{name}" for name in HEADERS["budgets"].split(","))

    def configured(rows: tuple[str, ...], name: str):
        return home.client.post(
            "/ingest/configured-csv",
            data={"source_asset_id": "plan", "source_name": "test"},
            files={"file": (name, "\n".join([mine, *rows]).encode(), "text/csv")},
        )

    refused = configured((row("budgets", 1), row("budgets", 1, 7)), "twice.csv")
    assert refused.status_code == 400, refused.text
    assert "rows 2 and 3" in refused.text
    response = configured((row("budgets", 2, 1), row("budgets", 3)), "plan.csv")
    assert response.status_code == 201, response.text
    run = response.json()["run"]["run_id"]
    assert response.json()["promotion"]["file_outcome"]["changed"] == 1
    assert home.run(run)["can_take_back"] is True
    assert home.take_back(run).status_code == 200
    assert_same_figures(home, other)


def test_upgrade_warehouse_reads_the_kept_files(tmp_path: Path) -> None:
    warehouse = tmp_path / "warehouse.duckdb"
    home = Household(tmp_path)
    home.install.warehouse = DuckDBStore.open(str(warehouse))
    home.client = home.install.client()
    imported(home, "budgets", source("budgets", 1, 2))
    for table in ("imported_file_run", "imported_file_row", "imported_file_kept"):
        home.install.warehouse.execute(f"DROP TABLE {table}")
    home.install.warehouse.close()
    settings = AppSettings.from_env(
        {
            "HOMELAB_ANALYTICS_DATA_DIR": str(tmp_path),
            "HOMELAB_ANALYTICS_CONFIG_DATABASE_PATH": str(tmp_path / "runs.db"),
            "HOMELAB_ANALYTICS_ANALYTICS_DATABASE_PATH": str(warehouse),
        }
    )
    code, receipt = run_warehouse_upgrade(settings)
    assert code == 0, receipt
    assert receipt["files_read"] == 1
    store = DuckDBStore.open(str(warehouse))
    assert store.fetchall("SELECT count(*) FROM imported_file_row") == [(2,)]
    store.close()


