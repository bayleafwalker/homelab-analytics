"""Payments to an account that a person said is their own.

A card bill has no bank reference in common with the card's file, so such a
payment is left out only when both sides are proven: its recipient number was
answered "own, this account", and that account has a booking of the same amount
and currency from a day before to five days after it. The warehouse keeps which
rows went where (never the number); the pairs are worked out again at every
refresh.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from packages.domains.finance.pipelines.transaction_models import (
    FACT_TRANSACTION_CURRENT_TABLE,
    IMPORT_TAKEN_BACK_TABLE,
)
from packages.storage.duckdb_store import DuckDBStore

TRANSFER_LINK_VIEW = "own_account_transfer_link"
NUMBER_PAYMENT_TABLE = "own_number_payment"
NUMBER_PAYMENT_COLUMNS: list[tuple[str, str]] = [
    ("run_id", "VARCHAR NOT NULL"),
    ("row_number", "INTEGER NOT NULL"),
    # The transaction this row is, as ``fact_transaction_current`` names it.
    ("entity_key", "VARCHAR NOT NULL"),
    # The answer about the recipient's number (``change_record.target_id``).
    ("target_id", "VARCHAR NOT NULL"),
    ("PRIMARY KEY", "(run_id, row_number)"),
]
NUMBER_ACCOUNT_TABLE = "own_number_account"
NUMBER_ACCOUNT_COLUMNS: list[tuple[str, str]] = [
    ("target_id", "VARCHAR PRIMARY KEY"),
    ("account_id", "VARCHAR NOT NULL"),
]
NUMBER_LINK_TABLE = "own_number_link"
NUMBER_LINK_COLUMNS: list[tuple[str, str]] = [
    ("income_entity_key", "VARCHAR NOT NULL"),
    ("expense_entity_key", "VARCHAR NOT NULL"),
]

_EARLY = timedelta(days=1)
_LATE = timedelta(days=5)


def account_identity(column: str) -> str:
    """Which account a typed name means; two spellings of one are not two."""
    return rf"LOWER(TRIM(REGEXP_REPLACE({column}, '\s+', ' ', 'g')))"


@dataclass(frozen=True, order=True)
class Movement:
    booked_at: date
    entity_key: str


def pair_by_date(
    payments: Iterable[Movement], receipts: Iterable[Movement]
) -> list[tuple[Movement, Movement]]:
    """One to one, in date order, as many as possible; all of one amount.

    Every payment's window is equally wide, so giving each, earliest first, the
    earliest money still free loses no pair.
    """
    pairs = []
    free = sorted(receipts)
    at = 0
    for payment in sorted(payments):
        while at < len(free) and free[at].booked_at < payment.booked_at - _EARLY:
            at += 1
        if at < len(free) and free[at].booked_at <= payment.booked_at + _LATE:
            pairs.append((payment, free[at]))
            at += 1
    return pairs


def ensure_own_number_storage(store: DuckDBStore) -> None:
    store.ensure_table(NUMBER_PAYMENT_TABLE, NUMBER_PAYMENT_COLUMNS)
    store.ensure_table(NUMBER_ACCOUNT_TABLE, NUMBER_ACCOUNT_COLUMNS)
    store.ensure_table(NUMBER_LINK_TABLE, NUMBER_LINK_COLUMNS)


def _payments_sql() -> str:
    """Payments to an answered number, out of another account than the answer's."""
    return f"""
        SELECT t.entity_key, t.booked_at, t.amount, t.normalized_currency AS currency,
               t.account_id, t.counterparty_name, MIN(p.target_id) AS target_id,
               MIN({account_identity('a.account_id')}) AS to_account,
               MIN(a.account_id) AS to_account_name
        FROM {NUMBER_PAYMENT_TABLE} p
        JOIN {NUMBER_ACCOUNT_TABLE} a USING (target_id)
        JOIN {FACT_TRANSACTION_CURRENT_TABLE} t ON t.entity_key = p.entity_key
        WHERE p.run_id NOT IN (SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE})
          AND t.amount < 0
          AND {account_identity('t.account_id')} <> {account_identity('a.account_id')}
          AND t.entity_key NOT IN (
              SELECT expense_entity_key FROM {TRANSFER_LINK_VIEW}
              WHERE link_kind = 'bank_reference')
        GROUP BY t.entity_key, t.booked_at, t.amount, t.normalized_currency,
                 t.account_id, t.counterparty_name
    """


def number_pairs(store: DuckDBStore) -> set[tuple[str, str]]:
    """(money in, payment) as the rows stand now. Bank reference pairs go first."""
    payments: dict[tuple[str, str, Any], list[Movement]] = defaultdict(list)
    for row in store.fetchall_dicts(_payments_sql()):
        key = (row["to_account"], row["currency"], -row["amount"])
        payments[key].append(Movement(row["booked_at"], row["entity_key"]))
    pairs: set[tuple[str, str]] = set()
    if payments:
        receipts: dict[tuple[str, str, Any], list[Movement]] = defaultdict(list)
        for row in store.fetchall_dicts(
            f"""
            SELECT entity_key, booked_at, amount, normalized_currency AS currency,
                   {account_identity('account_id')} AS account
            FROM {FACT_TRANSACTION_CURRENT_TABLE}
            WHERE amount > 0 AND entity_key NOT IN (
                SELECT income_entity_key FROM {TRANSFER_LINK_VIEW}
                WHERE link_kind = 'bank_reference')
            """
        ):
            key = (row["account"], row["currency"], row["amount"])
            receipts[key].append(Movement(row["booked_at"], row["entity_key"]))
        pairs = {
            (receipt.entity_key, payment.entity_key)
            for key, group in payments.items()
            for payment, receipt in pair_by_date(group, receipts.get(key, []))
        }
    return pairs


def pair_number_payments(store: DuckDBStore) -> None:
    """Write the pairs again, if they changed."""
    pairs = number_pairs(store)
    stored = {
        (str(income), str(expense))
        for income, expense in store.fetchall(
            f"SELECT income_entity_key, expense_entity_key FROM {NUMBER_LINK_TABLE}"
        )
    }
    if pairs == stored:
        return
    with store.atomic():
        store.execute(f"DELETE FROM {NUMBER_LINK_TABLE}")
        store.insert_rows(
            NUMBER_LINK_TABLE,
            [{"income_entity_key": i, "expense_entity_key": e} for i, e in sorted(pairs)],
        )


def number_transfers(store: DuckDBStore) -> list[dict[str, Any]]:
    """The pairs as they stand now, in the columns of the own-transfers mart."""
    facts = {}
    pairs = number_pairs(store)
    if pairs:
        facts = {
            str(row["entity_key"]): row
            for row in store.fetchall_dicts(
                "SELECT entity_key, booked_at, account_id, amount, "
                f"normalized_currency AS currency FROM {FACT_TRANSACTION_CURRENT_TABLE}"
            )
        }
    return [
        {
            "link_kind": "own_number",
            "currency": facts[expense]["currency"],
            "amount": -facts[expense]["amount"],
            "income_booked_at": facts[income]["booked_at"],
            "expense_booked_at": facts[expense]["booked_at"],
            "income_account_id": facts[income]["account_id"],
            "expense_account_id": facts[expense]["account_id"],
        }
        for income, expense in pairs
    ]


def answered_payments(store: DuckDBStore) -> list[dict[str, Any]]:
    """Every payment to an own account, and whether its money in was found."""
    return store.fetchall_dicts(
        f"""
        SELECT p.*, l.expense_entity_key IS NOT NULL AS found
        FROM ({_payments_sql()}) p
        LEFT JOIN {NUMBER_LINK_TABLE} l ON l.expense_entity_key = p.entity_key
        ORDER BY p.booked_at, p.amount, p.entity_key
        """
    )
