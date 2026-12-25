"""A long file takes a few statements, not one per row, and stores the same rows."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import duckdb
import pytest

from packages.pipelines.transformation_service import TransformationService
from packages.storage.duckdb_store import _INSERT_ROWS, DuckDBStore


class _Counting:
    def __init__(self, connection: Any) -> None:
        self._connection = connection
        self.inserts = 0

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)

    def execute(self, sql: str, *args: Any) -> Any:
        self.inserts += sql.lstrip().startswith("INSERT")
        return self._connection.execute(sql, *args)


def _row(number: int) -> dict[str, Any]:
    return {
        "booked_at": "2026-01-05",
        "account_id": "Demo",
        "counterparty_name": "Example Shop",
        "amount": Decimal(number) / 100,
        "currency": "EUR",
        "description": f"purchase {number}",
    }


def _inserts(rows: int) -> tuple[int, DuckDBStore]:
    connection = _Counting(duckdb.connect())
    store = DuckDBStore(connection)  # type: ignore[arg-type]
    service = TransformationService(store)
    connection.inserts = 0
    assert service.load_transactions([_row(n) for n in range(rows)], run_id="r") == rows
    return connection.inserts, store


def test_loading_transactions_does_not_take_a_statement_per_row() -> None:
    few, _ = _inserts(1)
    many, store = _inserts(3 * _INSERT_ROWS + 1)
    # Three more groups for each of the observations and the facts.
    assert many - few == 6
    assert store.fetchall(
        "SELECT COUNT(*), COUNT(DISTINCT description), SUM(amount), MAX(row_ordinal) "
        "FROM transaction_observation"
    ) == [(601, 601, Decimal("1803.0000"), 600)]


@pytest.fixture()
def store() -> DuckDBStore:
    store = DuckDBStore.memory()
    store.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, day DATE, amount DECIMAL(18,4), note VARCHAR)")
    return store


def test_mixed_values_and_gaps_are_stored_as_one_by_one(store: DuckDBStore) -> None:
    rows = [
        {"id": 1, "day": None, "amount": 1, "note": None},
        {"id": 2, "day": "2026-01-05", "amount": "2.5", "note": "a"},
        {"id": 3, "day": date(2026, 1, 6), "amount": Decimal("0.0001"), "note": "ä; 'b'"},
        {"id": 4, "day": None, "amount": None, "note": ""},
    ]
    assert store.insert_rows("t", rows) == 4
    assert store.fetchall("SELECT * FROM t ORDER BY id") == [
        (1, None, Decimal("1.0000"), None),
        (2, date(2026, 1, 5), Decimal("2.5000"), "a"),
        (3, date(2026, 1, 6), Decimal("0.0001"), "ä; 'b'"),
        (4, None, None, ""),
    ]


def test_every_row_is_stored_once_and_in_order(store: DuckDBStore) -> None:
    store.execute("CREATE TABLE plain (id INTEGER, note VARCHAR)")
    rows = [
        {"id": n, "note": f"n{n}"} if n % 2 else {"note": f"n{n}", "id": n} for n in range(450)
    ]
    store.insert_rows("plain", rows)
    assert store.fetchall("SELECT id, note FROM plain ORDER BY rowid") == [
        (n, f"n{n}") for n in range(450)
    ]


def test_a_row_without_a_column_is_an_error(store: DuckDBStore) -> None:
    with pytest.raises(KeyError):
        store.insert_rows("t", [{"id": 1, "note": "a"}, {"id": 2}])


def test_repeated_rows_are_skipped_or_refused(store: DuckDBStore) -> None:
    rows = [{"id": n % 90, "note": str(n)} for n in range(500)]
    assert store.insert_rows_or_ignore("t", rows) == 500
    # The first of each is kept, within a group and across groups.
    assert store.fetchall("SELECT COUNT(*), MAX(CAST(note AS INTEGER)) FROM t") == [(90, 89)]
    with pytest.raises(duckdb.ConstraintException):
        store.insert_rows("t", [{"id": 900, "note": ""}, {"id": 900, "note": ""}])
    assert store.fetchall("SELECT COUNT(*) FROM t WHERE id = 900") == [(0,)]
