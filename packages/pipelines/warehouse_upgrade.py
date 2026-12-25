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

After that, and also on a current warehouse, it reads the bank references of
imports that were loaded without them from the kept files, and rebuilds and
republishes the totals. This part never keeps the app from starting: until it
succeeds, transfers between own accounts stay counted. It adds rows to two tables
of its own (``bank_references``), so it needs no copy.

Only derived marts are rebuilt. Fact and dimension rows are never rewritten.
"""

from __future__ import annotations

import dataclasses
import hashlib
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.finance.pipelines.bank_references import (
    BANK_REFERENCE_RUN_TABLE,
    read_bank_references,
    unread_runs,
)
from packages.pipelines.household_packages import get_builtin_transformation_package_spec
from packages.pipelines.imported_files import read_imported_files
from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.reporting_upgrade import legacy_published_relations, run_upgrade
from packages.pipelines.transformation_service import TransformationService
from packages.shared.settings import AppSettings
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.postgres_reporting import PostgresReportingStore
from packages.storage.postgres_support import connect_with_retry
from packages.storage.runtime import build_blob_store, build_run_metadata_store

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
    "reporting_publication_snapshot": frozenset({"contract_version"}),
}
#: Columns the app itself adds to an older table when it opens the warehouse.
SELF_HEALED: dict[str, frozenset[str]] = {
    mart: frozenset({"state"})
    for mart in (
        "mart_affordability_ratios",
        "mart_budget_variance",
        "mart_budget_progress_current",
        "mart_budget_envelope_drift",
    )
}
_FREE_SPACE_MARGIN = 200 * 1024 * 1024


class UpgradeRefused(Exception):
    """Raised before anything is modified."""


def _columns(store: DuckDBStore) -> dict[str, dict[str, str]]:
    rows = store.fetchall(
        "SELECT table_name, column_name, data_type FROM duckdb_columns() "
        "WHERE schema_name = 'main' AND database_name = current_database() "
        # Views follow their tables; the app recreates them when it starts.
        "AND table_name NOT IN (SELECT view_name FROM duckdb_views() WHERE NOT internal)"
    )
    tables: dict[str, dict[str, str]] = {}
    for table, column, dtype in rows:
        tables.setdefault(str(table), {})[str(column)] = str(dtype)
    return tables


def _compare_schema(warehouse: Path) -> tuple[dict[str, list[str]], list[str]]:
    """(columns to add, other differences); raises on a gap nothing can fill."""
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
    unfillable: list[str] = []
    differences: list[str] = []
    for table in sorted(set(expected) & set(actual)):
        want, have = expected[table], actual[table]
        absent = set(want) - set(have) - SELF_HEALED.get(table, frozenset())
        if table.startswith("dim_"):
            absent = set()  # the app adds dimension attributes when it starts
        unknown = absent - ADDED_COLUMNS.get(table, frozenset())
        if unknown:
            unfillable.append(f"{table} lacks {', '.join(sorted(unknown))}")
        elif absent:
            missing[table] = sorted(absent)
        if set(have) - set(want):
            differences.append(f"{table} has unknown {', '.join(sorted(set(have) - set(want)))}")
        changed = [name for name in set(want) & set(have) if want[name] != have[name]]
        if changed:
            differences.append(f"{table} has another type for {', '.join(sorted(changed))}")
    if unfillable:
        raise _refusal(unfillable)
    return missing, differences


def _refusal(problems: list[str]) -> UpgradeRefused:
    return UpgradeRefused(
        "The warehouse has tables this release cannot upgrade: " + "; ".join(problems)
    )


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


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _fsync(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _copy_warehouse(warehouse: Path) -> Path:
    store = DuckDBStore.open(str(warehouse))
    try:
        store.execute("CHECKPOINT")
    finally:
        store.close()
    directory = warehouse.parent / "upgrade-copies"
    directory.mkdir(exist_ok=True)
    # A copy that was killed part-way is useless and would fill the volume.
    for abandoned in directory.glob("*.partial"):
        abandoned.unlink()
    size = warehouse.stat().st_size
    free = shutil.disk_usage(warehouse.parent).free
    if free < 2 * size + _FREE_SPACE_MARGIN:
        raise UpgradeRefused(
            f"Not enough free space for a safety copy: {free} bytes free, "
            f"{2 * size + _FREE_SPACE_MARGIN} needed."
        )
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    copy = directory / f"{warehouse.stem}-before-upgrade-{stamp}{warehouse.suffix}"
    partial = copy.with_suffix(".partial")
    shutil.copyfile(warehouse, partial)
    if _digest(partial) != _digest(warehouse):
        partial.unlink()
        raise UpgradeRefused("The safety copy does not match the warehouse.")
    _fsync(partial)
    partial.replace(copy)
    _fsync(directory)
    return copy


def _published_tables(target: tuple[str, str], names: list[str]) -> list[str]:
    dsn, schema = target
    with connect_with_retry(dsn) as connection:
        found = {
            row[0]
            for row in connection.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = %s AND table_name = ANY(%s)",
                (schema, names),
            ).fetchall()
        }
    return [name for name in names if name in found]


def _rebuild_charge_marts(warehouse: Path, target: tuple[str, str] | None) -> None:
    store = DuckDBStore.open(str(warehouse))
    try:
        service = TransformationService(store)
        service.refresh_publications(CHARGE_MARTS)
        if target is None:
            return
        dsn, schema = target
        publisher = PostgresReportingStore(dsn, schema=schema)
        published = _published_tables(target, list(CHARGE_MARTS))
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
    missing, differences = _compare_schema(warehouse)
    target = _postgres_target(settings)
    legacy_published: list[str] = []
    if target is None:
        settings = dataclasses.replace(settings, reporting_backend="duckdb")
    else:
        with connect_with_retry(target[0]) as connection:
            legacy_published = legacy_published_relations(connection, target[1])
    receipt["missing_columns"] = missing
    receipt["legacy_published"] = legacy_published
    if differences:
        receipt["differences"] = differences
    # A healthy install stops here: this runs before every start, so it reads
    # the catalogue only and never keeps a working app from starting.
    if not (missing or legacy_published or marker.exists()):
        receipt["status"] = "current"
        return
    if differences:
        raise _refusal(differences)
    # Refusals of the reporting upgrade (both stores) also come before any change.
    code, check = run_upgrade(settings, check_only=True)
    if code != 0:
        raise UpgradeRefused("; ".join(check.get("refusals") or [check.get("error", "")]))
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
        _fsync(marker)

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
    left, _ = _compare_schema(warehouse)
    if left:
        raise RuntimeError(f"Columns are still missing after the upgrade: {left}")
    marker.unlink()
    receipt["status"] = "upgraded"


def _account_service(settings: AppSettings) -> AccountTransactionService | None:
    if (
        settings.resolved_control_plane_backend == "sqlite"
        and not settings.resolved_config_database_path.is_file()
    ):
        return None  # Nothing was ever imported; do not create the file here.
    return AccountTransactionService(
        landing_root=settings.landing_root,
        metadata_repository=build_run_metadata_store(settings),
        blob_store=build_blob_store(settings),
    )


def _read_run_ids(warehouse: Path) -> set[str]:
    store = DuckDBStore.open(str(warehouse))
    try:
        if BANK_REFERENCE_RUN_TABLE not in _columns(store):
            return set()
        rows = store.fetchall(f"SELECT run_id FROM {BANK_REFERENCE_RUN_TABLE}")
        return {str(row[0]) for row in rows}
    finally:
        store.close()


def _link_earlier_imports(
    settings: AppSettings, check_only: bool, receipt: dict[str, Any]
) -> None:
    """Give imports loaded by an earlier release the same transfer links."""
    warehouse = Path(settings.resolved_analytics_database_path)
    service = _account_service(settings)
    if service is None:
        return
    pending = unread_runs(service, _read_run_ids(warehouse))
    marker = warehouse.with_name(warehouse.name + ".transfer-links-in-progress")
    if not (pending or marker.exists()):
        return
    if check_only:
        receipt["imports_to_read"] = len(pending)
        return
    # Reading is saved per import; the marker makes an interrupted rebuild or
    # publication happen again although every import is then already read.
    repeat = marker.exists()
    marker.touch()
    target = _postgres_target(settings)
    store = DuckDBStore.open(str(warehouse))
    try:
        transformation = TransformationService(store)
        read, unreadable = read_bank_references(service, transformation)
        receipt["imports_read"] = len(read)
        if unreadable:
            receipt["imports_unreadable"] = unreadable
        if not (read or repeat):
            marker.unlink()
            return
        accounts, budgets = (
            get_builtin_transformation_package_spec(package)
            for package in ("builtin_account_transactions", "builtin_budgets")
        )
        refreshed = transformation.refresh_publications(
            (*accounts.refresh_publication_keys, *budgets.refresh_publication_keys)
        )
        reporting = ReportingService(
            transformation,
            publication_store=(
                PostgresReportingStore(target[0], schema=target[1]) if target else None
            ),
            access_mode=(
                ReportingAccessMode.PUBLISHED if target else ReportingAccessMode.WAREHOUSE
            ),
        )
        if target is not None:
            published = _published_tables(target, refreshed)
            if "mart_monthly_cashflow" in published:
                published = list(dict.fromkeys(("mart_own_account_transfers", *published)))
            reporting.publish_publications(published)
        # As after an import: the newest month's snapshot shows the same totals.
        reporting.capture_publication_snapshots(refreshed)
    finally:
        store.close()
    marker.unlink()


def _read_earlier_files(
    settings: AppSettings, check_only: bool, receipt: dict[str, Any]
) -> None:
    """Keep the rows of loan, budget, subscription and price files loaded earlier.

    The figures do not change; the files can then be taken back.
    """
    service = _account_service(settings)
    if service is None or check_only:
        return
    store = DuckDBStore.open(str(settings.resolved_analytics_database_path))
    try:
        read, unreadable = read_imported_files(
            service.metadata_repository, service.blob_store, TransformationService(store)
        )
    finally:
        store.close()
    if read:
        receipt["files_read"] = len(read)
    if unreadable:
        receipt["files_unreadable"] = unreadable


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
    if receipt["status"] in ("current", "upgraded"):
        try:
            _link_earlier_imports(settings, check_only, receipt)
        except Exception as exc:  # noqa: BLE001 - the app works without the links
            receipt["transfer_links_error"] = f"{type(exc).__name__}: {exc}"
        try:
            _read_earlier_files(settings, check_only, receipt)
        except Exception as exc:  # noqa: BLE001 - tried again when the app settles
            receipt["kept_files_error"] = f"{type(exc).__name__}: {exc}"
    return 0, receipt
