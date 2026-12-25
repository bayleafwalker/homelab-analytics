"""Dated snapshots of current-only reporting publications.

Most reporting marts are rebuilt in place on every refresh. The month-keyed
ones (monthly cashflow, spend by category, utility trend) carry their own
history, but the "current state" publications — household overview,
attention items, recent changes, affordability ratios, the recurring cost
baseline and the subscription summary — only ever hold today's answer.

To give the reporting layer an honest as-of read, every publication refresh
captures the rows of those publications into ``reporting_publication_snapshot``
keyed by ``(publication_key, reference_month)``. ``reference_month`` is the
month the household's data ran through when the snapshot was taken (the latest
``booking_month`` in ``mart_monthly_cashflow``), so an as-of read for a month
returns the publication as it stood when that month was the newest published
month. A later refresh within the same reference month supersedes the earlier
snapshot; ``captured_at`` dates it.

Retention keeps the newest ``retention_months`` reference months per
publication (default 24). Months before the first capture have no snapshot,
and readers must say so rather than fall back to current rows.

The snapshot table lives wherever the reporting layer lives: the DuckDB
warehouse always holds a copy (written at refresh time, next to the marts),
and a Postgres reporting store, when configured, holds the copy that the
PUBLISHED access mode reads.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Callable, TypeVar, cast

from packages.domains.finance.pipelines.subscription_models import (
    MART_SUBSCRIPTION_SUMMARY_TABLE,
)
from packages.domains.finance.pipelines.transaction_models import (
    MART_MONTHLY_CASHFLOW_TABLE,
)
from packages.domains.overview.pipelines.overview_models import (
    MART_AFFORDABILITY_RATIOS_TABLE,
    MART_HOUSEHOLD_OVERVIEW_TABLE,
    MART_OPEN_ATTENTION_ITEMS_TABLE,
    MART_RECENT_SIGNIFICANT_CHANGES_TABLE,
    MART_RECURRING_COST_BASELINE_TABLE,
)
from packages.pipelines.snapshot_history import SnapshotHistory

SNAPSHOT_TABLE = "reporting_publication_snapshot"
SNAPSHOT_COLUMNS: list[tuple[str, str]] = [
    ("publication_key", "VARCHAR NOT NULL"),
    ("reference_month", "VARCHAR NOT NULL"),
    ("captured_at", "VARCHAR NOT NULL"),
    ("run_id", "VARCHAR"),
    ("row_count", "INTEGER NOT NULL"),
    ("rows_json", "VARCHAR NOT NULL"),
    # NULL marks a snapshot written before monetary publications kept one
    # row per currency. Its bytes are never rewritten; see
    # ``is_legacy_denomination_snapshot``.
    ("contract_version", "VARCHAR"),
]

# Snapshots of months that no import in force reaches any more. Kept for the
# release that restored months from here; ``snapshot_history`` replaces it.
CLOSED_SNAPSHOT_TABLE = "reporting_publication_snapshot_closed"
CLOSED_SNAPSHOT_COLUMNS: list[tuple[str, str]] = [
    *SNAPSHOT_COLUMNS,
    ("closed_at", "VARCHAR NOT NULL"),
]

# Version recorded on every snapshot written with currency-separated rows.
SNAPSHOT_CONTRACT_VERSION = "2.0.0"

# Publications with no history of their own. Month-keyed marts are not
# snapshotted: their rows already carry the month.
SNAPSHOT_PUBLICATIONS: frozenset[str] = frozenset(
    {
        MART_HOUSEHOLD_OVERVIEW_TABLE,
        MART_OPEN_ATTENTION_ITEMS_TABLE,
        MART_RECENT_SIGNIFICANT_CHANGES_TABLE,
        MART_AFFORDABILITY_RATIOS_TABLE,
        MART_RECURRING_COST_BASELINE_TABLE,
        MART_SUBSCRIPTION_SUMMARY_TABLE,
    }
)

DEFAULT_SNAPSHOT_RETENTION_MONTHS = 24

# Snapshotted publications whose pre-change rows could blend or omit a
# denomination: the overview, affordability and change marts summed across
# currencies, and attention items quote amounts in free text without one.
# Subscription summary and recurring baseline rows already carried their own
# ``currency`` per row, so their old snapshots stay readable.
MONETARY_SNAPSHOT_PUBLICATIONS: frozenset[str] = frozenset(
    {
        MART_HOUSEHOLD_OVERVIEW_TABLE,
        MART_OPEN_ATTENTION_ITEMS_TABLE,
        MART_RECENT_SIGNIFICANT_CHANGES_TABLE,
        MART_AFFORDABILITY_RATIOS_TABLE,
    }
)


def is_reference_month(value: object) -> bool:
    """True for a ``YYYY-MM`` string with a real month number."""
    if not isinstance(value, str) or len(value) != 7 or value[4] != "-":
        return False
    year, month = value[:4], value[5:]
    return year.isdigit() and month.isdigit() and 1 <= int(month) <= 12


def _json_default(value: Any) -> Any:
    # Mirrors apps.api.support.to_jsonable so an as-of read serialises the
    # same way the live read did when the snapshot was taken.
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    raise TypeError(f"Cannot snapshot value of type {type(value).__name__}")


@dataclass(frozen=True)
class PublicationSnapshot:
    publication_key: str
    reference_month: str
    captured_at: str
    run_id: str | None
    rows: list[dict[str, Any]]
    # None: written before currency-separated publications (legacy).
    contract_version: str | None = None

    @property
    def row_count(self) -> int:
        return len(self.rows)

    def metadata(self) -> dict[str, Any]:
        return {
            "publication_key": self.publication_key,
            "reference_month": self.reference_month,
            "captured_at": self.captured_at,
            "run_id": self.run_id,
            "row_count": self.row_count,
        }


def is_legacy_denomination_snapshot(
    relation_name: str, snapshot: PublicationSnapshot
) -> bool:
    """True when ``snapshot`` holds monetary rows of unknown denomination.

    Old snapshots blended currencies into one row, so their amounts cannot be
    attributed to any currency and must never be shown with another
    snapshot's, today's or another domain's currency. A legacy snapshot with
    no rows asserted no monetary value, so it stays a valid empty snapshot.
    """
    return (
        snapshot.contract_version is None
        and relation_name in MONETARY_SNAPSHOT_PUBLICATIONS
        and snapshot.row_count > 0
    )


@dataclass(frozen=True)
class SnapshotProjection:
    """Snapshot rows fitted to the publication's current columns.

    A snapshot keeps the rows exactly as they were published, so one taken
    before a mart gained or lost a column no longer matches the current
    model. ``missing_columns`` are current columns some snapshot row lacks
    (they read as null); ``dropped_columns`` are snapshot columns the mart no
    longer has (they are left out).
    """

    rows: list[dict[str, Any]]
    missing_columns: tuple[str, ...]
    dropped_columns: tuple[str, ...]

    @property
    def projected(self) -> bool:
        return bool(self.missing_columns or self.dropped_columns)


def project_snapshot_rows(
    rows: list[dict[str, Any]], columns: Sequence[str]
) -> SnapshotProjection:
    """Project snapshot rows onto ``columns``, in column order."""
    names = list(columns)
    wanted = set(names)
    missing = [name for name in names if any(name not in row for row in rows)]
    dropped = sorted({key for row in rows for key in row} - wanted)
    return SnapshotProjection(
        rows=[{name: row.get(name) for name in names} for row in rows],
        missing_columns=tuple(missing),
        dropped_columns=tuple(dropped),
    )


class PublicationSnapshotStore:
    """Snapshot table access over a DuckDB or Postgres reporting store.

    ``placeholder`` is the driver's parameter marker (``?`` for DuckDB,
    ``%s`` for psycopg). ``run_statements`` executes a list of
    ``(sql, params)`` in one transaction.
    """

    def __init__(
        self,
        store: Any,
        *,
        placeholder: str,
        run_statements: Any,
        table_exists: Any | None = None,
    ) -> None:
        self._store = store
        self._p = placeholder
        self._run_statements = run_statements
        self._table_exists = table_exists

    @classmethod
    def for_duckdb(cls, store: Any) -> PublicationSnapshotStore:
        def run_statements(statements: list[tuple[str, list[Any]]]) -> None:
            with store.atomic():
                for sql, params in statements:
                    store.execute(sql, params)

        def table_exists(table_name: str) -> bool:
            rows = store.fetchall(
                "SELECT 1 FROM information_schema.tables WHERE table_name = ?",
                [table_name],
            )
            return bool(rows)

        return cls(
            store,
            placeholder="?",
            run_statements=run_statements,
            table_exists=table_exists,
        )

    @classmethod
    def for_postgres(cls, store: Any) -> PublicationSnapshotStore:
        return cls(
            store,
            placeholder="%s",
            run_statements=lambda statements: store.execute_statements(statements),
            table_exists=store.table_exists,
        )

    def exists(self) -> bool:
        if self._table_exists is None:
            return True
        return bool(self._table_exists(SNAPSHOT_TABLE))

    def ensure(self) -> None:
        self._store.ensure_table(SNAPSHOT_TABLE, SNAPSHOT_COLUMNS)

    def write(
        self,
        snapshot: PublicationSnapshot,
        *,
        retention_months: int,
    ) -> None:
        """Replace the snapshot for its reference month, then apply retention."""
        self.ensure()
        p = self._p
        payload = json.dumps(snapshot.rows, default=_json_default, sort_keys=True)
        statements: list[tuple[str, list[Any]]] = [
            (
                f"DELETE FROM {SNAPSHOT_TABLE} "
                f"WHERE publication_key = {p} AND reference_month = {p}",
                [snapshot.publication_key, snapshot.reference_month],
            ),
            (
                f"INSERT INTO {SNAPSHOT_TABLE} "
                "(publication_key, reference_month, captured_at, run_id, row_count, "
                "rows_json, contract_version) "
                f"VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p})",
                [
                    snapshot.publication_key,
                    snapshot.reference_month,
                    snapshot.captured_at,
                    snapshot.run_id,
                    snapshot.row_count,
                    payload,
                    snapshot.contract_version or SNAPSHOT_CONTRACT_VERSION,
                ],
            ),
        ]
        statements += self._retention(snapshot.publication_key, retention_months)
        self._run_statements(statements)

    def _retention(self, publication_key: str, months: int) -> list[tuple[str, list[Any]]]:
        """Keep the newest ``months`` reference months of this publication."""
        if months <= 0:
            return []
        return [
            (
                f"DELETE FROM {SNAPSHOT_TABLE} "
                f"WHERE publication_key = {self._p} AND reference_month NOT IN ("
                f"SELECT reference_month FROM {SNAPSHOT_TABLE} "
                f"WHERE publication_key = {self._p} "
                f"ORDER BY reference_month DESC LIMIT {int(months)})",
                [publication_key, publication_key],
            )
        ]

    def captures(self) -> list[dict[str, Any]]:
        """Every snapshot held here, shown or set aside."""
        if self._table_exists is None:
            return []
        return [
            row
            for table in (SNAPSHOT_TABLE, CLOSED_SNAPSHOT_TABLE)
            if self._table_exists(table)
            for row in self._store.fetchall_dicts(f"SELECT * FROM {table}")
        ]

    def show(
        self,
        newest_month: str | None,
        chosen: list[dict[str, Any]],
        *,
        closed_at: str,
        retention_months: int,
    ) -> None:
        """Make the months shown exactly ``chosen``."""
        if not self.exists():
            return
        self.ensure()
        self._store.ensure_table(CLOSED_SNAPSHOT_TABLE, CLOSED_SNAPSHOT_COLUMNS)
        p = self._p
        columns = [name for name, _ in SNAPSHOT_COLUMNS]
        names = ", ".join(columns)
        # "" sorts before every month: without data, all are set aside.
        newest = newest_month or ""
        wanted = {
            (row["publication_key"], row["reference_month"], row["captured_at"]): row
            for row in chosen
        }
        live = {
            (row["publication_key"], row["reference_month"], row["captured_at"])
            for row in self._store.fetchall_dicts(
                f"SELECT publication_key, reference_month, captured_at FROM {SNAPSHOT_TABLE}"
            )
        }
        statements: list[tuple[str, list[Any]]] = [
            (
                f"INSERT INTO {CLOSED_SNAPSHOT_TABLE} ({names}, closed_at) "
                f"SELECT {names}, {p} FROM {SNAPSHOT_TABLE} WHERE reference_month > {p}",
                [closed_at, newest],
            )
        ]
        for key in sorted(live - wanted.keys()):
            statements.append(
                (
                    f"DELETE FROM {SNAPSHOT_TABLE} WHERE publication_key = {p} "
                    f"AND reference_month = {p} AND captured_at = {p}",
                    list(key),
                )
            )
        for key in sorted(wanted.keys() - live):
            statements.append(
                (
                    f"INSERT INTO {SNAPSHOT_TABLE} ({names}) "
                    f"VALUES ({', '.join(p for _ in columns)})",
                    [wanted[key][name] for name in columns],
                )
            )
        for publication_key in sorted({key[0] for key in wanted}):
            statements += self._retention(publication_key, retention_months)
        self._run_statements(statements)

    def read(
        self,
        publication_key: str,
        reference_month: str,
    ) -> PublicationSnapshot | None:
        if not self.exists():
            return None
        p = self._p
        rows = self._store.fetchall_dicts(
            # ``*``: a legacy table has no contract_version column yet.
            f"SELECT * FROM {SNAPSHOT_TABLE} "
            f"WHERE publication_key = {p} AND reference_month = {p} "
            "ORDER BY captured_at DESC LIMIT 1",
            [publication_key, reference_month],
        )
        if not rows:
            return None
        row = rows[0]
        decoded = json.loads(str(row["rows_json"]))
        return PublicationSnapshot(
            publication_key=str(row["publication_key"]),
            reference_month=str(row["reference_month"]),
            captured_at=str(row["captured_at"]),
            run_id=str(row["run_id"]) if row.get("run_id") is not None else None,
            rows=[dict(item) for item in decoded] if isinstance(decoded, list) else [],
            contract_version=(
                str(row["contract_version"])
                if row.get("contract_version") is not None
                else None
            ),
        )

    def months(self, publication_key: str) -> list[str]:
        if not self.exists():
            return []
        rows = self._store.fetchall_dicts(
            f"SELECT DISTINCT reference_month FROM {SNAPSHOT_TABLE} "
            f"WHERE publication_key = {self._p} ORDER BY reference_month",
            [publication_key],
        )
        return [str(row["reference_month"]) for row in rows]


# ---------------------------------------------------------------------------
# Warehouse copy
#
# The snapshot table sits next to the marts in DuckDB, but it is reporting
# state, not transformation behaviour, so it is reached through these
# store-level helpers rather than through TransformationService methods. Each
# helper runs as one unit on one warehouse handle: on the API's session facade
# (packages/pipelines/warehouse_session.py) that is a single lease of the
# declared mode, so the delete + insert + prune stays in one transaction and
# reads take a read-only handle.
# ---------------------------------------------------------------------------

T = TypeVar("T")


def run_on_warehouse(
    transformation_service: Any,
    label: str,
    fn: Callable[[Any], T],
    *,
    write: bool,
) -> T:
    """Run ``fn(store)`` on one warehouse handle of the requested mode."""
    sessions = getattr(transformation_service, "warehouse_sessions", None)
    if sessions is not None:
        return cast(
            T,
            sessions.call(label, lambda service: fn(service.store), write=write),
        )
    return fn(transformation_service.store)


def _history(store: Any) -> SnapshotHistory:
    return SnapshotHistory(store, SNAPSHOT_COLUMNS, (SNAPSHOT_TABLE, CLOSED_SNAPSHOT_TABLE))


def record_warehouse_snapshot(
    transformation_service: Any,
    snapshot: PublicationSnapshot,
    *,
    retention_months: int,
    published: Sequence[dict[str, Any]] = (),
) -> None:
    """``published`` are the published copy's snapshots, kept before they go."""

    def record(store: Any) -> None:
        with store.atomic():
            history = _history(store)
            history.keep_unknown()
            history.keep(list(published))
            PublicationSnapshotStore.for_duckdb(store).write(
                snapshot, retention_months=retention_months
            )
            history.keep_unknown()
            history.note_state(
                snapshot.publication_key, snapshot.reference_month, snapshot.captured_at
            )

    run_on_warehouse(transformation_service, "reporting_snapshots.record", record, write=True)


def show_snapshots_in_force(
    transformation_service: Any,
    publication_store: Any | None,
    *,
    retention_months: int,
    emptied: Sequence[str] = (),
) -> None:
    """Make both copies show what the imports in force showed at the time.

    ``emptied`` publications have nothing to show for the newest month.
    """
    newest = warehouse_reference_month(transformation_service)
    closed_at = datetime.now(UTC).isoformat()
    published = (
        None
        if publication_store is None
        else PublicationSnapshotStore.for_postgres(publication_store)
    )
    # The published copy may have months this warehouse never captured, as
    # after restoring an older warehouse. They are read before anything goes.
    known = [] if published is None else published.captures()

    def show(store: Any) -> list[dict[str, Any]]:
        with store.atomic():
            history = _history(store)
            history.keep_unknown()
            history.keep(known)
            chosen = [
                row
                for row in history.shown(newest)
                if row["reference_month"] != newest or row["publication_key"] not in emptied
            ]
            PublicationSnapshotStore.for_duckdb(store).show(
                newest, chosen, closed_at=closed_at, retention_months=retention_months
            )
            return chosen

    chosen = run_on_warehouse(
        transformation_service, "reporting_snapshots.show", show, write=True
    )
    if published is not None:
        published.show(
            newest, chosen, closed_at=closed_at, retention_months=retention_months
        )


def read_warehouse_snapshot(
    transformation_service: Any,
    publication_key: str,
    reference_month: str,
) -> PublicationSnapshot | None:
    return run_on_warehouse(
        transformation_service,
        "reporting_snapshots.read",
        lambda store: PublicationSnapshotStore.for_duckdb(store).read(
            publication_key, reference_month
        ),
        write=False,
    )


def warehouse_snapshot_months(transformation_service: Any, publication_key: str) -> list[str]:
    return run_on_warehouse(
        transformation_service,
        "reporting_snapshots.months",
        lambda store: PublicationSnapshotStore.for_duckdb(store).months(publication_key),
        write=False,
    )


def warehouse_reference_month(transformation_service: Any) -> str | None:
    """The newest published booking month: what a snapshot is keyed by."""

    def _read(store: Any) -> str | None:
        exists = store.fetchall(
            "SELECT 1 FROM information_schema.tables WHERE table_name = ?",
            [MART_MONTHLY_CASHFLOW_TABLE],
        )
        if not exists:
            return None
        result = store.fetchall(f"SELECT MAX(booking_month) FROM {MART_MONTHLY_CASHFLOW_TABLE}")
        value = result[0][0] if result else None
        month = str(value) if value is not None else None
        return month if is_reference_month(month) else None

    return run_on_warehouse(
        transformation_service, "reporting_snapshots.reference_month", _read, write=False
    )
