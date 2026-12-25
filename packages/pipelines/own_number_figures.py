"""Figures that do not show the own-account pairs the rows now give.

The change marks say which answers have been worked in, not which rows. The
pairs can change under unchanged marks: an earlier release ran in between and
computed without them, or a payment file that could not be read is back.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Any

from packages.domains.finance.pipelines.own_account_transfers import get_own_account_transfers
from packages.domains.finance.pipelines.own_number_links import number_transfers
from packages.domains.finance.pipelines.own_numbers import answered_since
from packages.domains.finance.pipelines.transaction_recompute import write_import_mark
from packages.pipelines.import_changes import figures_version
from packages.pipelines.imported_files import on_warehouse
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.runs_in_force import OWN_ACCOUNT, ChangeReader


def _compared(rows: Iterable[Mapping[str, Any]]) -> Counter[tuple[str, ...]]:
    # A published store may hand back other types than the warehouse.
    return Counter(
        (
            str(row["currency"]),
            f"{Decimal(str(row['amount'])):.4f}",
            str(row["income_booked_at"])[:10],
            str(row["expense_booked_at"])[:10],
            str(row["income_account_id"]),
            str(row["expense_account_id"]),
        )
        for row in rows
        if row["link_kind"] == "own_number"
    )


def reopen_stale_figures(
    transformation_service: Any,
    reporting_service: ReportingService | None,
    metadata_repository: ChangeReader,
) -> None:
    """Set the marks back if the figures lag behind the pairs.

    Settling then computes and publishes them again, and finishes that after a
    stop like any other change.
    """
    if not metadata_repository.list_changes(OWN_ACCOUNT):
        return
    applied, published, _ = figures_version(transformation_service)
    if answered_since(metadata_repository, min(applied, published)):
        return  # Settling computes them anyway.

    def read(service: Any) -> tuple[Counter, Counter]:
        store = service.store
        return (
            _compared(number_transfers(store)),
            _compared(get_own_account_transfers(store)),
        )

    wanted, shown = on_warehouse(
        transformation_service, "own_accounts.compare", read, write=False
    )
    stale = shown != wanted
    if not stale and reporting_service is not None:
        try:
            stale = _compared(reporting_service.get_own_account_transfers()) != wanted
        except KeyError:
            pass  # Never published, so no page shows an old figure.
    if not stale:
        return

    def reopen(service: Any) -> None:
        with service.store.atomic():
            write_import_mark(service.store, "warehouse", 0)
            write_import_mark(service.store, "published", 0)

    on_warehouse(transformation_service, "own_accounts.reopen", reopen, write=True)
