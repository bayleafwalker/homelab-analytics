"""Read the calendar's two relations, and fill them where no import has.

An import, a take-back and every other change refresh them with the other
marts. After an upgrade, or after an older release has run, nothing has.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from packages.domains.finance.pipelines.almanac_coverage import stated_period
from packages.domains.finance.pipelines.almanac_figures import Held, Household, Row
from packages.domains.finance.pipelines.almanac_marts import (
    ALMANAC_STAMP_TABLE,
    MART_ACCOUNT_COVERAGE_TABLE,
    MART_ALMANAC_TRANSACTION_TABLE,
    almanac_marts_behind,
    almanac_stamp,
    remember_files,
)
from packages.pipelines.imported_files import on_warehouse
from packages.pipelines.reporting_service import (
    PublicationMissingError,
    PublicationNotPublishedError,
    ReportingService,
)
from packages.pipelines.transformation_service import TransformationService
from packages.shared.household_time import local_date

ALMANAC_RELATIONS = (MART_ACCOUNT_COVERAGE_TABLE, MART_ALMANAC_TRANSACTION_TABLE)


def read_calendar(
    reporting_service: ReportingService, zone: ZoneInfo, first: date, last: date
) -> tuple[Household, list[Row]]:
    try:
        coverage, rows = reporting_service.get_calendar(from_date=first, to_date=last)
    except PublicationMissingError:
        raise
    except PublicationNotPublishedError:
        coverage, rows = [], []  # Nothing published yet is nothing known.
    return household_of(coverage, zone), [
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
        for row in rows
    ]


def household_of(coverage: Iterable[Mapping[str, Any]], zone: ZoneInfo) -> Household:
    return Household(
        [
            Held(
                row["run_id"],
                row["account_key"],
                row["account_id"],
                row["first_row"],
                row["last_row"],
                stated_period(row["file_name"] or ""),
                _day_of(row["landed_at"], zone),
                row["currency"],
                bool(row["has_outgoing"]),
            )
            for row in coverage
        ]
    )


def _day_of(utc: datetime, zone: ZoneInfo) -> date:
    return local_date(utc.replace(tzinfo=timezone.utc), zone)


def _mark(store: Any) -> tuple[str, bool]:
    """The warehouse's stamp, and whether it holds nothing at all."""
    empty = not store.fetchall(f"SELECT 1 FROM {MART_ACCOUNT_COVERAGE_TABLE} LIMIT 1")
    return almanac_stamp(store), empty


def _published_stamp(published_store: Any) -> str | None:
    if not published_store.table_exists(ALMANAC_STAMP_TABLE):
        return None
    found = published_store.fetchall_dicts(f"SELECT stamp FROM {ALMANAC_STAMP_TABLE}")
    return found[0]["stamp"] if found else None


def _differs(published: str | None, stamp: str, empty: bool) -> bool:
    # Nothing is published for an install that has nothing.
    return published != stamp and not (published is None and empty)


def published_calendar_is_stale(
    transformation_service: Any, reporting_service: ReportingService
) -> bool:
    """Whether another process changed the warehouse and did not publish it."""
    store = getattr(reporting_service, "publication_store", None)
    if store is None:
        return False
    # Before the warehouse is held: an unreachable store can take long to say so.
    published = _published_stamp(store)
    return on_warehouse(
        transformation_service,
        "almanac.compare",
        lambda service: _differs(published, *_mark(service.store)),
        write=False,
    )


def catch_up_almanac(
    transformation_service: Any, reporting_service: ReportingService
) -> None:
    """Bring both relations, and what is published of them, up to the rows."""
    changes = reporting_service.calendar_changes

    def refresh(service: TransformationService) -> tuple[str, bool]:
        remember_files(service.store, service.run_metadata_store)
        with service.store.atomic():
            if almanac_marts_behind(service.store):
                service.refresh_publications(list(ALMANAC_RELATIONS))
            return _mark(service.store)

    stamp, empty = on_warehouse(transformation_service, "almanac.refresh", refresh, write=True)
    # A warehouse-only or substitute reporting service has nothing to publish to.
    store = getattr(reporting_service, "publication_store", None)
    if store is not None and _differs(_published_stamp(store), stamp, empty):
        reporting_service.publish_publications(list(ALMANAC_RELATIONS))
    reporting_service.calendar_caught_up(changes)
