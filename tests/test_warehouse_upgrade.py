"""A warehouse created by the first deployed release upgrades and keeps its data.

``fixtures/warehouse_schema_v0_1_2.sql`` is the schema that release created, plus
the one mart a later release added in its old shape. This is the release check for
upgrading from the oldest deployed version.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from packages.pipelines import warehouse_upgrade
from packages.pipelines.transformation_service import TransformationService
from packages.pipelines.warehouse_upgrade import run_warehouse_upgrade
from packages.shared.settings import AppSettings
from packages.storage.duckdb_store import DuckDBStore
from tests.test_saved_uploads import Install, _facts

FIXTURES = Path(__file__).parent / "fixtures"
SCHEMA = (FIXTURES / "warehouse_schema_v0_1_2.sql").read_text(encoding="utf-8")
EXPORT = (FIXTURES / "op_account_export_synthetic.csv").read_bytes()


def _settings(root: Path) -> AppSettings:
    return AppSettings.from_env({"HOMELAB_ANALYTICS_DATA_DIR": str(root)})


def _old_warehouse(root: Path) -> Path:
    path = Path(_settings(root).resolved_analytics_database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(path)) as connection:
        connection.execute(SCHEMA)
    return path


def _upgrade(root: Path, **kwargs: bool) -> tuple[int, dict]:
    return run_warehouse_upgrade(_settings(root), **kwargs)


def _copies(path: Path) -> list[Path]:
    return sorted(path.parent.glob("upgrade-copies/*"))


class FileInstall(Install):
    def __init__(self, root: Path, warehouse: Path) -> None:
        super().__init__(root)
        self.warehouse.close()
        self.warehouse = DuckDBStore.open(str(warehouse))


def _import(client):
    return client.post(
        "/ingest/account-transactions",
        data={"account_id": "Household account"},
        files={"file": ("export.csv", EXPORT, "text/csv")},
    )


def test_a_saved_run_that_failed_twice_finishes_after_the_upgrade(tmp_path: Path) -> None:
    path = _old_warehouse(tmp_path)
    old = FileInstall(tmp_path, path)
    client = old.client()
    assert _import(client).status_code == 500
    [run] = client.get("/runs").json()["runs"]
    assert run["awaiting_reports"] is True
    assert client.post(f"/runs/{run['run_id']}/retry").status_code == 500
    old.warehouse.close()

    code, receipt = _upgrade(tmp_path)
    assert code == 0, receipt
    assert receipt["status"] == "upgraded"
    assert receipt["missing_columns"]["mart_subscription_summary"] == ["charge_id"]
    assert len(receipt["missing_columns"]) == 11

    upgraded = FileInstall(tmp_path, path)
    upgraded.published = old.published
    client = upgraded.client()
    response = client.post(f"/runs/{run['run_id']}/retry")
    assert response.status_code == 201, response.text
    assert _facts(upgraded) == 5
    [month] = client.get("/reports/monthly-cashflow").json()["rows"]
    assert month["transaction_count"] == 5
    assert float(month["income"]) == 2500.0
    assert float(month["expense"]) == pytest.approx(118.10)
    assert client.get("/runs").json()["runs"][0]["awaiting_reports"] is False


def test_the_upgrade_keeps_rows_and_a_copy_and_runs_once(tmp_path: Path) -> None:
    path = _old_warehouse(tmp_path)
    with duckdb.connect(str(path)) as connection:
        connection.execute("CREATE TABLE kept_by_an_extension (x INTEGER)")
        connection.execute("INSERT INTO kept_by_an_extension VALUES (7)")
    before = path.read_bytes()

    assert _upgrade(tmp_path, check_only=True)[1]["status"] == "upgrade_needed"
    assert not _copies(path)
    code, receipt = _upgrade(tmp_path)
    assert code == 0, receipt
    [copy] = _copies(path)
    assert str(copy) == receipt["copy"]
    assert copy.read_bytes() == before
    with duckdb.connect(str(path), read_only=True) as connection:
        assert connection.execute("SELECT x FROM kept_by_an_extension").fetchall() == [(7,)]

    assert _upgrade(tmp_path)[1]["status"] == "current"
    assert _copies(path) == [copy]


def test_nothing_to_do_on_a_fresh_install(tmp_path: Path) -> None:
    assert _upgrade(tmp_path)[1]["status"] == "nothing_to_upgrade"
    path = Path(_settings(tmp_path).resolved_analytics_database_path)
    path.parent.mkdir(parents=True)

    store = DuckDBStore.open(str(path))
    TransformationService(store)
    store.close()
    assert _upgrade(tmp_path)[1]["status"] == "current"
    assert not _copies(path)


@pytest.mark.parametrize(
    "drift",
    [
        "ALTER TABLE fact_transaction DROP COLUMN description",
        "ALTER TABLE mart_monthly_cashflow ADD COLUMN surprise VARCHAR",
    ],
)
def test_unknown_drift_is_refused_before_anything_changes(tmp_path: Path, drift: str) -> None:
    path = _old_warehouse(tmp_path)
    with duckdb.connect(str(path)) as connection:
        connection.execute(drift)
    before = path.read_bytes()
    code, receipt = _upgrade(tmp_path)
    assert (code, receipt["status"]) == (2, "refused"), receipt
    assert drift.split()[2] in receipt["error"]
    assert path.read_bytes() == before
    assert not _copies(path)


def test_an_interrupted_upgrade_is_repeated_with_the_first_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _old_warehouse(tmp_path)

    def stop(*args: object) -> None:
        raise RuntimeError("stopped")

    with monkeypatch.context() as patched:
        patched.setattr(warehouse_upgrade, "_rebuild_charge_marts", stop)
        code, receipt = _upgrade(tmp_path)
    assert (code, receipt["status"]) == (1, "incomplete")
    [copy] = _copies(path)
    code, receipt = _upgrade(tmp_path)
    assert (code, receipt["status"]) == (0, "upgraded"), receipt
    assert receipt["copy"] == str(copy)
    assert _copies(path) == [copy]


def test_no_copy_without_room_for_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _old_warehouse(tmp_path)
    monkeypatch.setattr(warehouse_upgrade, "_FREE_SPACE_MARGIN", 2**62)
    code, receipt = _upgrade(tmp_path)
    assert (code, receipt["status"]) == (2, "refused")
    assert "free space" in receipt["error"]
    assert not _copies(path)


def test_a_killed_copy_is_removed_before_the_next_one(tmp_path: Path) -> None:
    path = _old_warehouse(tmp_path)
    (path.parent / "upgrade-copies").mkdir()
    (path.parent / "upgrade-copies" / "warehouse-before-upgrade-x.partial").write_bytes(b"half")
    assert _upgrade(tmp_path)[0] == 0
    [copy] = _copies(path)
    assert copy.suffix == ".duckdb"


def test_a_current_install_starts_without_reading_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _old_warehouse(tmp_path)
    assert _upgrade(tmp_path)[0] == 0
    with duckdb.connect(str(path)) as connection:
        connection.execute("ALTER TABLE mart_monthly_cashflow ADD COLUMN surprise VARCHAR")

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the full preflight ran")

    monkeypatch.setattr(warehouse_upgrade, "run_upgrade", refuse)
    code, receipt = _upgrade(tmp_path)
    assert (code, receipt["status"]) == (0, "current"), receipt
    assert receipt["differences"] == ["mart_monthly_cashflow has unknown surprise"]


def test_columns_the_app_adds_itself_are_not_drift(tmp_path: Path) -> None:
    path = _old_warehouse(tmp_path)
    assert _upgrade(tmp_path)[0] == 0
    store = DuckDBStore.open(str(path))
    TransformationService(store)
    store.close()
    with duckdb.connect(str(path)) as connection:
        connection.execute("ALTER TABLE mart_budget_variance DROP COLUMN state")
        table = connection.execute(
            "SELECT table_name, column_name FROM duckdb_columns() "
            "WHERE table_name LIKE 'dim_%' AND column_name = 'source_run_id' LIMIT 1"
        ).fetchone()
        assert table
        connection.execute(f"ALTER TABLE {table[0]} DROP COLUMN {table[1]}")
        # A view over that table as an older release made it, without the column.
        view = f"rpt_current_{table[0]}"
        assert connection.execute(
            "SELECT 1 FROM duckdb_views() WHERE view_name = ?", [view]
        ).fetchone()
        connection.execute(f"CREATE OR REPLACE VIEW {view} AS SELECT * FROM {table[0]}")
    code, receipt = _upgrade(tmp_path)
    assert (code, receipt["status"]) == (0, "current"), receipt
