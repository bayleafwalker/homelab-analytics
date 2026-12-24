"""Bring a warehouse created by an earlier release up to the current schema.

``python -m apps.worker.main upgrade-warehouse [--check]``; run it before the
API and worker open the file (they must be stopped).

``ensure_table`` only creates missing tables, so marts created by an earlier
release keep their old columns. Nothing else applies ``migrations/duckdb`` to an
installed warehouse. This step:

1. compares every existing table with a freshly created schema and refuses any
   difference it does not know how to fix, before changing anything;
2. does nothing when the warehouse and published tables are already current;
3. otherwise copies the warehouse next to itself, adds the missing columns,
   rebuilds the affected marts from facts (``upgrade-reporting``) and
   republishes them;
4. leaves a marker while it works, so an interrupted run is repeated.

Only derived marts are rebuilt. Fact and dimension rows are never rewritten.
"""

from __future__ import annotations

import dataclasses
import hashlib
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from psycopg import sql

from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.reporting_upgrade import run_upgrade
from packages.pipelines.transformation_service import TransformationService
from packages.shared.settings import AppSettings
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.postgres_reporting import PostgresReportingStore
from packages.storage.postgres_support import connect_with_retry

CHARGE_MARTS = ("mart_subscription_summary", "mart_upcoming_fixed_costs_30d")
#: Columns added after the first deployed release. Anything else missing is drift.
ADDED_COLUMNS: dict[str, frozenset[str]] = {
    **{mart: frozenset({"charge_id"}) for mart in CHARGE_MARTS},
    **{
        mart: frozenset({"currency"})
        for mart in (
            "mart_monthly_cashflow",
            "mart_monthly_cashflow_by_counterparty",
            "mart_spend_by_category_monthly",
            "mart_account_balance_trend",
            "mart_spend_by_weekday_hour",
            "mart_transaction_anomalies_current",
            "mart_recent_significant_changes",
            "mart_usage_vs_price_summary",
        )
    },
    "mart_utility_cost_summary": frozenset({"usage_observations"}),
    "mart_affordability_ratios": frozenset({"state"}),
    "reporting_publication_snapshot": frozenset({"contract_version"}),
}
_BATTERY_MART = "mart_battery_plan_outcome"
_FREE_SPACE_MARGIN = 200 * 1024 * 1024


class UpgradeRefused(Exception):
    """Raised before anything is modified."""


def _columns(store: DuckDBStore) -> dict[str, dict[str, str]]:
    rows = store.fetchall(
        "SELECT table_name, column_name, data_type FROM duckdb_columns() "
        "WHERE schema_name = 'main' AND database_name = current_database()"
    )
    tables: dict[str, dict[str, str]] = {}
    for table, column, dtype in rows:
        tables.setdefault(str(table), {})[str(column)] = str(dtype)
    return tables


def _missing_columns(warehouse: Path) -> dict[str, list[str]]:
    """Known missing columns per table; raises on any other difference."""
    fresh = DuckDBStore.memory()
    try:
        TransformationService(fresh)
        expected = _columns(fresh)
    finally:
        fresh.close()
    store = DuckDBStore.open(str(warehouse))
    try:
        actual = _columns(store)
    finally:
        store.close()
    missing: dict[str, list[str]] = {}
    problems: list[str] = []
    for table in sorted(set(expected) & set(actual)):
        want, have = expected[table], actual[table]
        absent = set(want) - set(have)
        unknown = absent - ADDED_COLUMNS.get(table, frozenset())
        if unknown:
            problems.append(f"{table} lacks {', '.join(sorted(unknown))}")
        if set(have) - set(want):
            problems.append(f"{table} has unknown {', '.join(sorted(set(have) - set(want)))}")
        changed = [name for name in set(want) & set(have) if want[name] != have[name]]
        if changed:
            problems.append(f"{table} has another type for {', '.join(sorted(changed))}")
        if absent and not unknown:
            missing[table] = sorted(absent)
    if problems:
        raise UpgradeRefused(
            "The warehouse has tables this release cannot upgrade: " + "; ".join(problems)
        )
    return missing


def _postgres_target(settings: AppSettings) -> tuple[str, str] | None:
    """(dsn, schema) when published tables exist in PostgreSQL."""
    if settings.reporting_backend.lower() != "postgres":
        return None
    dsn = settings.resolved_reporting_postgres_dsn
    if not dsn:
        raise UpgradeRefused("The reporting PostgreSQL DSN is not configured.")
    schema = settings.reporting_schema
    with connect_with_retry(dsn) as connection:
        found = connection.execute(
            "SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", (schema,)
        ).fetchone()
    return (dsn, schema) if found else None


def _battery_coverage_is_not_null(target: tuple[str, str]) -> bool:
    dsn, schema = target
    with connect_with_retry(dsn) as connection:
        row = connection.execute(
            "SELECT is_nullable FROM information_schema.columns WHERE table_schema = %s "
            "AND table_name = %s AND column_name = 'coverage_pct'",
            (schema, _BATTERY_MART),
        ).fetchone()
    return row is not None and row[0] == "NO"


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _copy_warehouse(warehouse: Path) -> Path:
    store = DuckDBStore.open(str(warehouse))
    try:
        store.execute("CHECKPOINT")
    finally:
        store.close()
    size = warehouse.stat().st_size
    free = shutil.disk_usage(warehouse.parent).free
    if free < 2 * size + _FREE_SPACE_MARGIN:
        raise UpgradeRefused(
            f"Not enough free space for a safety copy: {free} bytes free, "
            f"{2 * size + _FREE_SPACE_MARGIN} needed."
        )
    directory = warehouse.parent / "upgrade-copies"
    directory.mkdir(exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    copy = directory / f"{warehouse.stem}-before-upgrade-{stamp}{warehouse.suffix}"
    partial = copy.with_suffix(".partial")
    shutil.copyfile(warehouse, partial)
    if _digest(partial) != _digest(warehouse):
        partial.unlink()
        raise UpgradeRefused("The safety copy does not match the warehouse.")
    partial.replace(copy)
    return copy


def _rebuild_charge_marts(warehouse: Path, target: tuple[str, str] | None) -> None:
    store = DuckDBStore.open(str(warehouse))
    try:
        service = TransformationService(store)
        service.refresh_publications(CHARGE_MARTS)
        if target is None:
            return
        dsn, schema = target
        publisher = PostgresReportingStore(dsn, schema=schema)
        with connect_with_retry(dsn) as connection:
            published = [
                row[0]
                for row in connection.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = %s AND table_name = ANY(%s)",
                    (schema, list(CHARGE_MARTS)),
                ).fetchall()
            ]
        ReportingService(
            service,
            publication_store=publisher,
            access_mode=ReportingAccessMode.PUBLISHED,
        ).publish_publications(published)
    finally:
        store.close()


def _upgrade(settings: AppSettings, check_only: bool, receipt: dict[str, Any]) -> None:
    warehouse = Path(settings.resolved_analytics_database_path)
    if not warehouse.is_file():
        receipt["status"] = "nothing_to_upgrade"
        return
    marker = warehouse.with_name(warehouse.name + ".upgrade-in-progress")
    missing = _missing_columns(warehouse)
    target = _postgres_target(settings)
    if target is None:
        settings = dataclasses.replace(settings, reporting_backend="duckdb")
    # Refusals of the reporting upgrade (both stores) also come before any change.
    code, check = run_upgrade(settings, check_only=True)
    if code != 0:
        raise UpgradeRefused("; ".join(check.get("refusals") or [check.get("error", "")]))
    legacy_published = [
        name
        for name, state in (check.get("postgres") or {}).get("states", {}).items()
        if state == "legacy"
    ]
    relax_battery = target is not None and _battery_coverage_is_not_null(target)
    receipt["missing_columns"] = missing
    receipt["legacy_published"] = legacy_published
    if not (missing or legacy_published or relax_battery or marker.exists()):
        receipt["status"] = "current"
        return
    if check_only:
        receipt["status"] = "upgrade_needed"
        return

    if marker.exists():
        # Keep the copy from before the first attempt; do not copy a half upgrade.
        receipt["copy"] = marker.read_text().strip()
    else:
        copy = _copy_warehouse(warehouse)
        receipt["copy"] = str(copy)
        marker.write_text(f"{copy}\n")

    store = DuckDBStore.open(str(warehouse))
    try:
        with store.atomic():
            for mart in CHARGE_MARTS:
                if "charge_id" in missing.get(mart, []):
                    store.execute(f"ALTER TABLE {mart} ADD COLUMN charge_id VARCHAR")
    finally:
        store.close()
    code, reporting = run_upgrade(settings, check_only=False)
    if code != 0:
        raise RuntimeError(reporting.get("error") or "; ".join(reporting.get("refusals") or []))
    _rebuild_charge_marts(warehouse, target)
    if relax_battery and target is not None:
        dsn, schema = target
        with connect_with_retry(dsn) as connection:
            connection.execute(
                sql.SQL("ALTER TABLE {} ALTER COLUMN coverage_pct DROP NOT NULL").format(
                    sql.Identifier(schema, _BATTERY_MART)
                )
            )
    left = _missing_columns(warehouse)
    if left:
        raise RuntimeError(f"Columns are still missing after the upgrade: {left}")
    marker.unlink()
    receipt["status"] = "upgraded"


def run_warehouse_upgrade(
    settings: AppSettings, *, check_only: bool = False
) -> tuple[int, dict[str, Any]]:
    """Exit codes: 0 done or nothing to do, 1 failed part-way, 2 refused."""
    receipt: dict[str, Any] = {"status": "started"}
    try:
        _upgrade(settings, check_only, receipt)
    except UpgradeRefused as exc:
        receipt.update(status="refused", error=str(exc))
        return 2, receipt
    except Exception as exc:  # noqa: BLE001 - reported in the receipt
        receipt.update(status="incomplete", error=f"{type(exc).__name__}: {exc}")
        return 1, receipt
    return 0, receipt
