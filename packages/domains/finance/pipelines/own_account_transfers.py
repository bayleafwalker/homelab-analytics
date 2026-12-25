"""Money moved between two imported accounts of the household.

Links are views: they are worked out from the rows in the warehouse each time
they are read and are never stored. When the rows of an import disappear, the
other side counts again; when they come back, so does the link.

Only certain links exist. Today there is one kind, ``bank_reference``: both
bookings carry the same bank reference, with opposite amounts, in two different
accounts, and no third booking carries it. Equal amounts on near dates are never
enough. A later kind (the recipient is a registered own number) adds its rows to
the link view; it may have one side only, so either side can be empty.
"""

from __future__ import annotations

from typing import Any

from packages.domains.finance.pipelines.bank_references import BANK_REFERENCE_TABLE
from packages.domains.finance.pipelines.transaction_models import (
    FACT_TRANSACTION_CURRENT_TABLE,
    IMPORT_TAKEN_BACK_TABLE,
)
from packages.storage.duckdb_store import DuckDBStore

TRANSFER_LINK_VIEW = "own_account_transfer_link"
#: The transactions that are income or spending: all but the linked ones.
COUNTED_TRANSACTION_VIEW = "fact_transaction_counted"

MART_OWN_ACCOUNT_TRANSFERS_TABLE = "mart_own_account_transfers"
MART_OWN_ACCOUNT_TRANSFERS_COLUMNS: list[tuple[str, str]] = [
    ("link_kind", "VARCHAR NOT NULL"),
    ("currency", "VARCHAR NOT NULL"),
    ("amount", "DECIMAL(18,4) NOT NULL"),
    # The two sides can fall in different months.
    ("income_booking_month", "VARCHAR"),
    ("expense_booking_month", "VARCHAR"),
    ("income_booked_at", "DATE"),
    ("expense_booked_at", "DATE"),
    ("income_account_id", "VARCHAR"),
    ("expense_account_id", "VARCHAR"),
    ("income_counterparty", "VARCHAR"),
    ("expense_counterparty", "VARCHAR"),
]
OWN_ACCOUNT_TRANSFERS_ORDER = (
    "COALESCE(expense_booked_at, income_booked_at), amount DESC, "
    "expense_account_id, income_account_id"
)

#: Which account a typed name means. The account register will replace this one
#: expression; until then two spellings of a name are not two accounts.
_ACCOUNT_IDENTITY = r"LOWER(TRIM(REGEXP_REPLACE(t.account_id, '\s+', ' ', 'g')))"


def ensure_own_account_transfer_storage(store: DuckDBStore) -> None:
    """Needs the bank reference and current transaction tables."""
    store.ensure_table(MART_OWN_ACCOUNT_TRANSFERS_TABLE, MART_OWN_ACCOUNT_TRANSFERS_COLUMNS)
    store.execute(
        f"""
        CREATE OR REPLACE VIEW {TRANSFER_LINK_VIEW} AS
        WITH referenced AS (
            -- One row per booking, however many files it was imported from.
            SELECT DISTINCT r.reference_kind, r.bank_reference, t.entity_key,
                   {_ACCOUNT_IDENTITY} AS account, t.amount, t.normalized_currency
            FROM {BANK_REFERENCE_TABLE} r
            JOIN {FACT_TRANSACTION_CURRENT_TABLE} t ON t.entity_key = r.entity_key
            WHERE r.run_id NOT IN (SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE})
        )
        SELECT 'bank_reference' AS link_kind,
               MAX(CASE WHEN amount > 0 THEN entity_key END) AS income_entity_key,
               MAX(CASE WHEN amount < 0 THEN entity_key END) AS expense_entity_key
        FROM referenced
        GROUP BY reference_kind, bank_reference
        HAVING COUNT(*) = 2
           AND SUM(amount) = 0
           AND MAX(amount) > 0
           AND COUNT(DISTINCT account) = 2
           AND COUNT(DISTINCT normalized_currency) = 1
        """
    )
    store.execute(
        f"""
        CREATE OR REPLACE VIEW {COUNTED_TRANSACTION_VIEW} AS
        SELECT t.entity_key, t.booked_at, t.booking_month, t.account_id,
               t.counterparty_name, t.amount, t.normalized_currency, t.direction
        FROM {FACT_TRANSACTION_CURRENT_TABLE} t
        WHERE NOT EXISTS (
            SELECT 1 FROM {TRANSFER_LINK_VIEW} l WHERE l.income_entity_key = t.entity_key
        ) AND NOT EXISTS (
            SELECT 1 FROM {TRANSFER_LINK_VIEW} l WHERE l.expense_entity_key = t.entity_key
        )
        """
    )


def refresh_own_account_transfers(store: DuckDBStore) -> int:
    names = ", ".join(name for name, _ in MART_OWN_ACCOUNT_TRANSFERS_COLUMNS)
    store.execute(f"DELETE FROM {MART_OWN_ACCOUNT_TRANSFERS_TABLE}")
    store.execute(
        f"""
        INSERT INTO {MART_OWN_ACCOUNT_TRANSFERS_TABLE} ({names})
        SELECT l.link_kind,
               COALESCE(i.normalized_currency, e.normalized_currency),
               ABS(COALESCE(i.amount, e.amount)),
               i.booking_month, e.booking_month, i.booked_at, e.booked_at,
               i.account_id, e.account_id, i.counterparty_name, e.counterparty_name
        FROM {TRANSFER_LINK_VIEW} l
        LEFT JOIN {FACT_TRANSACTION_CURRENT_TABLE} i ON i.entity_key = l.income_entity_key
        LEFT JOIN {FACT_TRANSACTION_CURRENT_TABLE} e ON e.entity_key = l.expense_entity_key
        """
    )
    return store.fetchall(f"SELECT COUNT(*) FROM {MART_OWN_ACCOUNT_TRANSFERS_TABLE}")[0][0]


def get_own_account_transfers(
    store: DuckDBStore, *, month: str | None = None
) -> list[dict[str, Any]]:
    """Transfers with at least one side booked in ``month``; all without one."""
    return store.fetchall_dicts(
        f"SELECT * FROM {MART_OWN_ACCOUNT_TRANSFERS_TABLE} "
        "WHERE ? IS NULL OR income_booking_month = ? OR expense_booking_month = ? "
        f"ORDER BY {OWN_ACCOUNT_TRANSFERS_ORDER}",
        [month, month, month],
    )
