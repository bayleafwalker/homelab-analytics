"""Read the calendar's two relations, and fill them where no import has.

An import, a take-back and every other change refresh them with the other
marts. After an upgrade, or after an older release has run, nothing has.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

from packages.domains.finance.pipelines.almanac_coverage import FileName
from packages.domains.finance.pipelines.almanac_figures import Held, Household, Row
from packages.domains.finance.pipelines.almanac_marts import (
    MART_ACCOUNT_COVERAGE_TABLE,
    MART_ALMANAC_TRANSACTION_TABLE,
    almanac_marts_behind,
)
from packages.pipelines.imported_files import on_warehouse
from packages.pipelines.reporting_service import (
    PublicationMissingError,
    PublicationNotPublishedError,
    ReportingService,
)
from packages.pipelines.transformation_service import TransformationService
from packages.shared.household_time import local_date
from packages.storage.run_metadata import RunMetadataStore

ALMANAC_RELATIONS = (MART_ACCOUNT_COVERAGE_TABLE, MART_ALMANAC_TRANSACTION_TABLE)


def read_household(
    reporting_service: ReportingService,
    metadata_repository: RunMetadataStore,
    zone: ZoneInfo,
) -> Household:
    return household_of(
        _published(reporting_service.get_account_coverage), metadata_repository, zone
    )


def household_of(
    coverage_rows: Iterable[dict[str, Any]],
    metadata_repository: RunMetadataStore,
    zone: ZoneInfo,
) -> Household:
    held = [
        Held(
            row["run_id"],
            row["account_key"],
            row["account_id"],
            row["first_row"],
            row["last_row"],
            row["currency"],
            bool(row["has_outgoing"]),
        )
        for row in coverage_rows
    ]
    run_ids = {item.run_id for item in held if item.run_id}
    return Household(held, _file_names(metadata_repository, run_ids, zone))


def read_rows(
    reporting_service: ReportingService, first: date, last: date
) -> list[Row]:
    return [
        Row(
            row["booked_at"],
            row["account_key"],
            row["account_id"],
            row["counterparty_name"],
            row["amount"],
            row["currency"],
            row["category"],
            bool(row["own_move"]),
        )
        for row in _published(
            lambda: reporting_service.get_almanac_transactions(from_date=first, to_date=last)
        )
    ]


def _published(read: Any) -> list[dict[str, Any]]:
    """Nothing published yet is nothing known, not an error."""
    try:
        return read()
    except PublicationMissingError:
        raise
    except PublicationNotPublishedError:
        return []


def _file_names(
    metadata_repository: RunMetadataStore, run_ids: Iterable[str], zone: ZoneInfo
) -> dict[str, list[FileName]]:
    """The names each loaded file arrived under.

    The same file uploaded again is refused as a duplicate. Its name can still
    state a later period: an account with no new bookings exports the same rows.
    """
    runs = {run.run_id: run for run in metadata_repository.list_runs()}
    again: dict[tuple[str, str], list[Any]] = {}
    for run in runs.values():
        if {issue.code for issue in run.issues} == {"duplicate_file"}:
            again.setdefault((run.sha256, run.dataset_name), []).append(run)
    return {
        run_id: [
            FileName(run.file_name, local_date(run.created_at, zone))
            for run in (
                runs[run_id],
                *again.get((runs[run_id].sha256, runs[run_id].dataset_name), ()),
            )
        ]
        for run_id in run_ids
        if run_id in runs
    }


def catch_up_almanac(
    transformation_service: Any, reporting_service: ReportingService | None
) -> bool:
    """Bring both relations up to the warehouse; True if there was work."""
    # A warehouse-only or substitute reporting service has nothing to publish to.
    store = getattr(reporting_service, "publication_store", None)

    def refresh(service: TransformationService) -> bool:
        with service.store.atomic():
            if not almanac_marts_behind(service.store):
                return False
            service.refresh_publications(list(ALMANAC_RELATIONS))
            return True

    changed = on_warehouse(transformation_service, "almanac.refresh", refresh, write=True)
    if reporting_service is None or store is None:
        return changed
    # An earlier attempt may have stopped between refreshing and publishing.
    # Nothing is published for an install that has nothing.
    behind = changed or any(
        _count(store, name) != _count_in(transformation_service, name)
        for name in ALMANAC_RELATIONS
    )
    if behind:
        reporting_service.publish_publications(list(ALMANAC_RELATIONS))
    return behind


def _count(store: Any, relation: str) -> int:
    if not store.table_exists(relation):
        return 0
    return int(store.fetchall_dicts(f"SELECT count(*) AS n FROM {relation}")[0]["n"])


def _count_in(transformation_service: Any, relation: str) -> int:
    return on_warehouse(
        transformation_service,
        "almanac.count",
        lambda service: int(service.store.fetchall(f"SELECT count(*) FROM {relation}")[0][0]),
        write=False,
    )
