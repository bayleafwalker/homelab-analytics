"""What the calendar reads: which days each file showed, and every booking.

Both are rebuilt from the rows in force, so take-back, bring-back, category
changes and own-account answers reach them like every other mart.
"""

from __future__ import annotations

from datetime import date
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

MART_ACCOUNT_COVERAGE_TABLE = "mart_account_coverage"
#: One row per file, account and currency: its first and last booking.
MART_ACCOUNT_COVERAGE_COLUMNS: list[tuple[str, str]] = [
    ("run_id", "VARCHAR"),
    ("account_key", "VARCHAR NOT NULL"),
    ("account_id", "VARCHAR NOT NULL"),
    ("currency", "VARCHAR NOT NULL"),
    ("first_row", "DATE NOT NULL"),
    ("last_row", "DATE NOT NULL"),
    ("has_outgoing", "BOOLEAN NOT NULL"),
]
ACCOUNT_COVERAGE_ORDER = "account_key, currency, first_row, last_row, run_id"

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

_COVERAGE_SOURCE = f"""
    SELECT b.run_id, {account_identity("ob.account_id")} AS account_key,
           MAX(ob.account_id) AS account_id, UPPER(TRIM(ob.currency)) AS currency,
           MIN(ob.booked_at) AS first_row, MAX(ob.booked_at) AS last_row,
           BOOL_OR(ob.amount < 0) AS has_outgoing
    FROM {TRANSACTION_OBSERVATION_TABLE} ob
    JOIN {INGEST_BATCH_TABLE} b USING (batch_id)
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
    for table, columns, _ in _SOURCES:
        store.ensure_table(table, columns)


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


def live_coverage(store: DuckDBStore) -> list[dict[str, Any]]:
    """``mart_account_coverage`` as it would be now, inside a change too."""
    return store.fetchall_dicts(f"{_COVERAGE_SOURCE} ORDER BY {ACCOUNT_COVERAGE_ORDER}")


def live_day_sums(store: DuckDBStore) -> dict[tuple[date, str], tuple[Any, Any]]:
    """Money in and out per day and currency, own moves left out."""
    pair_number_payments(store)
    return {
        (row["booked_at"], row["currency"]): (row["money_in"], row["money_out"])
        for row in store.fetchall_dicts(
            "SELECT booked_at, currency, "
            "coalesce(sum(amount) FILTER (WHERE amount > 0), 0) AS money_in, "
            "coalesce(-sum(amount) FILTER (WHERE amount < 0), 0) AS money_out "
            f"FROM ({_TRANSACTION_SOURCE}) WHERE NOT own_move GROUP BY ALL"
        )
    }


def accounts_of_runs(store: DuckDBStore) -> dict[str, list[str]]:
    """The accounts each loaded file has rows of, taken back or not."""
    found: dict[str, list[str]] = {}
    for row in store.fetchall_dicts(
        f"""
        SELECT b.run_id, MAX(ob.account_id) AS account_id
        FROM {TRANSACTION_OBSERVATION_TABLE} ob
        JOIN {INGEST_BATCH_TABLE} b USING (batch_id)
        WHERE b.run_id IS NOT NULL
        GROUP BY b.run_id, {account_identity("ob.account_id")}
        ORDER BY account_id
        """
    ):
        found.setdefault(row["run_id"], []).append(row["account_id"])
    return found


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
