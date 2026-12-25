"""Make the figures follow what was taken back or brought back.

The change record is written first. ``settle_import_changes`` then brings the
warehouse and the published tables up to it, and notes how far each has come.
It repeats safely, so whatever stopped it, calling it again finishes the work.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from typing import Any, TypeVar, cast

from packages.domains.finance.pipelines.scenario_service import get_latest_transaction_run_id
from packages.domains.finance.pipelines.transaction_models import (
    FACT_TRANSACTION_CURRENT_TABLE,
    INGEST_BATCH_TABLE,
    MART_MONTHLY_CASHFLOW_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.domains.finance.pipelines.transaction_recompute import (
    read_import_mark,
    read_taken_back,
    recompute_transactions,
    write_import_mark,
)
from packages.pipelines.account_overlap import books_accounts
from packages.pipelines.household_packages import BUILTIN_TRANSFORMATION_PACKAGE_SPECS
from packages.pipelines.reporting_service import ReportingService, publish_account_figures
from packages.pipelines.reporting_snapshots import show_snapshots_in_force
from packages.pipelines.runs_in_force import ChangeReader, ImportState, import_state
from packages.pipelines.transformation_service import TransformationService
from packages.storage.run_metadata import IngestionRunRecord

T = TypeVar("T")

_WAREHOUSE = "warehouse"
_PUBLISHED = "published"
_ACCOUNT_PACKAGE = next(
    spec
    for spec in BUILTIN_TRANSFORMATION_PACKAGE_SPECS
    if spec.handler_key == "account_transactions"
)
#: Every table computed from account transactions. A new one belongs in that
#: package: its imports and taking back an import then both refresh it.
ACCOUNT_MARTS = _ACCOUNT_PACKAGE.refresh_publication_keys
ACCOUNT_PUBLICATIONS = _ACCOUNT_PACKAGE.publication_keys


def can_be_taken_back(run: IngestionRunRecord) -> bool:
    """Only imports of account transactions, whichever route they came by."""
    return run.passed and books_accounts(run.header)


def _on_warehouse(
    transformation_service: Any,
    label: str,
    fn: Callable[[TransformationService], T],
    *,
    write: bool,
) -> T:
    sessions = getattr(transformation_service, "warehouse_sessions", None)
    if sessions is not None:
        return cast(T, sessions.call(label, fn, write=write))
    return fn(transformation_service)


def _version(service: TransformationService) -> tuple[int, int, int]:
    batches = service.store.fetchall(f"SELECT count(*) FROM {INGEST_BATCH_TABLE}")
    return (
        read_import_mark(service.store, _WAREHOUSE),
        read_import_mark(service.store, _PUBLISHED),
        int(batches[0][0]),
    )


def figures_version(transformation_service: Any) -> tuple[int, int, int]:
    """Differs whenever an import was loaded, taken back or brought back."""
    return _on_warehouse(transformation_service, "import_changes.read", _version, write=False)


def after_account_publish(
    reporting_service: ReportingService, started_at: tuple[int, int, int]
) -> None:
    """Catch up with changes that arrived while an import was being published."""
    service = reporting_service.transformation_service
    repository = _on_warehouse(
        service, "import_changes.runs", lambda owner: owner.run_metadata_store, write=False
    )
    if repository is None:
        return
    if not settle_import_changes(service, reporting_service, repository):
        if figures_version(service) != started_at:
            _publish(service, reporting_service, repository)


def apply_import_changes(service: TransformationService, state: ImportState) -> None:
    """Recompute rows and marts, as one transaction with the note that it is done."""
    with service.store.atomic():
        recompute_transactions(
            service.store, read_taken_back(service.store) ^ state.taken_back, state.taken_back
        )
        service.refresh_publications(ACCOUNT_MARTS)
        write_import_mark(service.store, _WAREHOUSE, state.seq)


def settle_import_changes(
    transformation_service: Any,
    reporting_service: ReportingService | None,
    metadata_repository: ChangeReader,
) -> bool:
    """Bring all figures up to the change records; True if there was work."""

    def apply(service: TransformationService) -> None:
        with service.store.atomic():
            # Read again while holding the lock: an older state must not win.
            state = import_state(metadata_repository)
            if read_import_mark(service.store, _WAREHOUSE) < state.seq:
                apply_import_changes(service, state)

    target = import_state(metadata_repository).seq
    applied, published, _ = figures_version(transformation_service)
    if min(applied, published) >= target:
        return False
    if applied < target:
        _on_warehouse(transformation_service, "import_changes.apply", apply, write=True)
    # Another process may load or change something between reading rows here
    # and writing them to the published store; the last one to write looks again.
    for _ in range(5):
        before = figures_version(transformation_service)
        _publish(transformation_service, reporting_service, metadata_repository)
        if figures_version(transformation_service) == before:
            break
    else:
        raise RuntimeError("the figures kept changing while they were published")

    def finish(service: TransformationService) -> None:
        if read_import_mark(service.store, _PUBLISHED) < before[0]:
            write_import_mark(service.store, _PUBLISHED, before[0])

    _on_warehouse(transformation_service, "import_changes.published", finish, write=True)
    return True


def _publish(
    transformation_service: Any,
    reporting_service: ReportingService | None,
    metadata_repository: ChangeReader,
) -> None:
    if reporting_service is None:
        return
    latest = _on_warehouse(
        transformation_service,
        "import_changes.latest",
        lambda service: get_latest_transaction_run_id(service.store),
        write=False,
    )
    publish_account_figures(
        reporting_service,
        publications=ACCOUNT_PUBLICATIONS,
        marts=ACCOUNT_MARTS,
        run_id=latest,
    )
    show_snapshots_in_force(
        transformation_service,
        reporting_service.publication_store,
        retention_months=reporting_service.snapshot_retention_months,
    )


class _Undo(Exception):
    pass


def preview_import_change(
    transformation_service: Any,
    metadata_repository: ChangeReader,
    run_id: str,
    *,
    in_force: bool,
) -> dict[str, Any]:
    """Make the change in a transaction, read the result, and roll it back."""

    def measure(service: TransformationService) -> dict[str, Any]:
        store = service.store
        result: dict[str, Any] = {}

        def rows() -> int:
            found = store.fetchall(
                f"SELECT count(*) FROM {FACT_TRANSACTION_CURRENT_TABLE} WHERE entity_key IN ("
                f"SELECT entity_key FROM {TRANSACTION_OBSERVATION_TABLE} "
                f"JOIN {INGEST_BATCH_TABLE} b USING (batch_id) WHERE b.run_id = ?)",
                [run_id],
            )
            return int(found[0][0])

        def months() -> dict[tuple[str, str], tuple[Any, Any]]:
            return {
                (row["booking_month"], row["currency"]): (row["income"], row["expense"])
                for row in store.fetchall_dicts(f"SELECT * FROM {MART_MONTHLY_CASHFLOW_TABLE}")
            }

        with suppress(_Undo), store.atomic():
            taken_back = import_state(metadata_repository).taken_back
            after_change = taken_back - {run_id} if in_force else taken_back | {run_id}
            rows_before, months_before = rows(), months()
            recompute_transactions(store, {run_id}, after_change)
            # Not through the service: that would record confidence as well.
            service.publication_refresh_registry.refresh(service, (MART_MONTHLY_CASHFLOW_TABLE,))
            rows_after, months_after = rows(), months()
            nothing = (0, 0)
            result = {
                "rows_changed": abs(rows_after - rows_before),
                "rows_unchanged": min(rows_after, rows_before),
                "months": [
                    {
                        "month": key[0],
                        "currency": key[1],
                        "income_before": str(months_before.get(key, nothing)[0]),
                        "income_after": str(months_after.get(key, nothing)[0]),
                        "expense_before": str(months_before.get(key, nothing)[1]),
                        "expense_after": str(months_after.get(key, nothing)[1]),
                    }
                    for key in sorted(months_before.keys() | months_after.keys())
                    if months_before.get(key) != months_after.get(key)
                ],
            }
            raise _Undo
        return result

    return _on_warehouse(transformation_service, "import_changes.preview", measure, write=True)
