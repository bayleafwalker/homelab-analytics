"""What the calendar reads: which days each file showed, and every booking.

Both are rebuilt from the rows in force, so take-back, bring-back, category
changes and own-account answers reach them like every other mart.
"""

from __future__ import annotations

from datetime import date, timezone
from typing import Any

from packages.domains.finance.pipelines.own_account_transfers import (
    COUNTED_TRANSACTION_VIEW,
)
from packages.domains.finance.pipelines.own_number_links import (
    account_identity,
    pair_number_payments,
)
from packages.domains.finance.pipelines.transaction_models import (
    CURRENT_DIM_COUNTERPARTY_VIEW,
    FACT_TRANSACTION_CURRENT_TABLE,
    IMPORT_TAKEN_BACK_TABLE,
    INGEST_BATCH_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import RunMetadataStore

MART_ACCOUNT_COVERAGE_TABLE = "mart_account_coverage"
#: What the run record says of a loaded file. It never changes, so it is read once.
ALMANAC_FILE_TABLE = "almanac_file"
ALMANAC_FILE_COLUMNS: list[tuple[str, str]] = [
    ("run_id", "VARCHAR NOT NULL"),
    ("file_name", "VARCHAR NOT NULL"),
    ("landed_at", "TIMESTAMP NOT NULL"),
]

#: One row per file, account and currency: its first and last booking.
MART_ACCOUNT_COVERAGE_COLUMNS: list[tuple[str, str]] = [
    ("run_id", "VARCHAR"),
    ("account_key", "VARCHAR NOT NULL"),
    ("account_id", "VARCHAR NOT NULL"),
    ("currency", "VARCHAR NOT NULL"),
    ("first_row", "DATE NOT NULL"),
    ("last_row", "DATE NOT NULL"),
    ("has_outgoing", "BOOLEAN NOT NULL"),
    ("file_name", "VARCHAR"),
    #: UTC. The run record's time, or else when the rows were loaded.
    ("landed_at", "TIMESTAMP NOT NULL"),
]
ACCOUNT_COVERAGE_ORDER = (
    "account_key, currency, first_row, last_row, run_id, landed_at"
)

MART_ALMANAC_TRANSACTION_TABLE = "mart_almanac_transaction"
MART_ALMANAC_TRANSACTION_COLUMNS: list[tuple[str, str]] = [
    ("booked_at", "DATE NOT NULL"),
    ("account_key", "VARCHAR NOT NULL"),
    ("account_id", "VARCHAR NOT NULL"),
    ("counterparty_name", "VARCHAR NOT NULL"),
    ("amount", "DECIMAL(18,4) NOT NULL"),
    ("currency", "VARCHAR NOT NULL"),
    ("category", "VARCHAR"),
    ("own_move", "BOOLEAN NOT NULL"),
]
ALMANAC_TRANSACTION_ORDER = (
    "booked_at, account_key, counterparty_name, amount, currency"
)

ALMANAC_STAMP_TABLE = "almanac_published_stamp"
ALMANAC_STAMP_COLUMNS: list[tuple[str, str]] = [("stamp", "VARCHAR NOT NULL")]

_COVERAGE_SOURCE = f"""
    SELECT b.run_id, {account_identity("ob.account_id")} AS account_key,
           MAX(ob.account_id) AS account_id, UPPER(TRIM(ob.currency)) AS currency,
           MIN(ob.booked_at) AS first_row, MAX(ob.booked_at) AS last_row,
           BOOL_OR(ob.amount < 0) AS has_outgoing, f.file_name,
           COALESCE(f.landed_at, b.landed_at AT TIME ZONE 'UTC') AS landed_at
    FROM {TRANSACTION_OBSERVATION_TABLE} ob
    JOIN {INGEST_BATCH_TABLE} b USING (batch_id)
    LEFT JOIN {ALMANAC_FILE_TABLE} f ON f.run_id = b.run_id
    WHERE NOT coalesce(b.run_id IN (SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE}), FALSE)
    GROUP BY ALL
"""

_TRANSACTION_SOURCE = f"""
    SELECT t.booked_at, {account_identity("t.account_id")} AS account_key, t.account_id,
           t.counterparty_name, t.amount, t.normalized_currency AS currency, d.category,
           c.entity_key IS NULL AS own_move
    FROM {FACT_TRANSACTION_CURRENT_TABLE} t
    LEFT JOIN {COUNTED_TRANSACTION_VIEW} c ON c.entity_key = t.entity_key
    LEFT JOIN {CURRENT_DIM_COUNTERPARTY_VIEW} d ON d.counterparty_name = t.counterparty_name
"""

_SOURCES = (
    (MART_ACCOUNT_COVERAGE_TABLE, MART_ACCOUNT_COVERAGE_COLUMNS, _COVERAGE_SOURCE),
    (MART_ALMANAC_TRANSACTION_TABLE, MART_ALMANAC_TRANSACTION_COLUMNS, _TRANSACTION_SOURCE),
)


def ensure_almanac_storage(store: DuckDBStore) -> None:
    store.ensure_table(ALMANAC_FILE_TABLE, ALMANAC_FILE_COLUMNS)
    for table, columns, _ in _SOURCES:
        store.ensure_table(table, columns)


def remember_files(store: DuckDBStore, runs: RunMetadataStore | None) -> None:
    if runs is None:
        return
    for row in store.fetchall_dicts(
        f"SELECT DISTINCT run_id FROM {INGEST_BATCH_TABLE} WHERE run_id IS NOT NULL "
        f"AND run_id NOT IN (SELECT run_id FROM {ALMANAC_FILE_TABLE})"
    ):
        try:
            run = runs.get_run(row["run_id"])
        except KeyError:
            continue
        store.execute(
            f"INSERT INTO {ALMANAC_FILE_TABLE} VALUES (?, ?, ?)",
            [
                run.run_id,
                run.file_name,
                run.created_at.astimezone(timezone.utc).replace(tzinfo=None),
            ],
        )


def _rebuild(
    store: DuckDBStore, table: str, columns: list[tuple[str, str]], source: str
) -> int:
    names = ", ".join(name for name, _ in columns)
    store.execute(f"DELETE FROM {table}")
    store.execute(f"INSERT INTO {table} ({names}) SELECT {names} FROM ({source})")
    return int(store.fetchall(f"SELECT COUNT(*) FROM {table}")[0][0])


def refresh_account_coverage(store: DuckDBStore) -> int:
    return _rebuild(store, *_SOURCES[0])


def refresh_almanac_transactions(store: DuckDBStore) -> int:
    pair_number_payments(store)
    return _rebuild(store, *_SOURCES[1])


def almanac_marts_behind(store: DuckDBStore) -> bool:
    """Whether the rows changed without these two: an upgrade, or an older release."""
    pair_number_payments(store)
    for table, columns, source in _SOURCES:
        names = ", ".join(name for name, _ in columns)
        kept, expected = f"SELECT {names} FROM {table}", f"SELECT {names} FROM ({source})"
        if store.fetchall(
            f"(({kept} EXCEPT ALL {expected}) UNION ALL "
            f"({expected} EXCEPT ALL {kept})) LIMIT 1"
        ):
            return True
    return False


def almanac_stamp(store: DuckDBStore) -> str:
    """A mark of what the two relations hold, whoever changed it."""
    return "|".join(
        "{}:{}".format(
            *store.fetchall(
                f"SELECT COUNT(*), COALESCE(SUM(hash(t)::HUGEINT), 0) FROM {table} t"
            )[0]
        )
        for table, _, _ in _SOURCES
    )


def almanac_tables(
    store: DuckDBStore,
) -> list[tuple[str, list[tuple[str, str]], list[dict[str, Any]]]]:
    """Everything that is published together."""
    return [
        (MART_ACCOUNT_COVERAGE_TABLE, MART_ACCOUNT_COVERAGE_COLUMNS, get_account_coverage(store)),
        (
            MART_ALMANAC_TRANSACTION_TABLE,
            MART_ALMANAC_TRANSACTION_COLUMNS,
            get_almanac_transactions(store),
        ),
        (ALMANAC_STAMP_TABLE, ALMANAC_STAMP_COLUMNS, [{"stamp": almanac_stamp(store)}]),
    ]


def get_account_coverage(store: DuckDBStore) -> list[dict[str, Any]]:
    return store.fetchall_dicts(
        f"SELECT * FROM {MART_ACCOUNT_COVERAGE_TABLE} ORDER BY {ACCOUNT_COVERAGE_ORDER}"
    )


def get_almanac_transactions(
    store: DuckDBStore, *, from_date: date | None = None, to_date: date | None = None
) -> list[dict[str, Any]]:
    return store.fetchall_dicts(
        f"SELECT * FROM {MART_ALMANAC_TRANSACTION_TABLE} "
        "WHERE (? IS NULL OR booked_at >= ?) AND (? IS NULL OR booked_at <= ?) "
        f"ORDER BY {ALMANAC_TRANSACTION_ORDER}",
        [from_date, from_date, to_date, to_date],
    )
