"""The one ordering of open attention items.

``mart_open_attention_items.severity`` is 1=low, 2=medium, 3=high (see
``overview_models``). Every read orders here, in Python, after the rows leave
their store: DuckDB, Postgres collations and JavaScript string comparison
disagree on ties, so no store or consumer decides the order a second time.
Consumers keep the order they receive.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from decimal import Decimal, InvalidOperation
from typing import Any, TypeVar

_Row = TypeVar("_Row", bound=Mapping[str, Any])

_KNOWN_PRIORITIES = (1, 2, 3)
_TIE_COLUMNS = ("item_type", "title", "item_id", "source_domain", "detail")


def attention_priority(severity: Any) -> int | None:
    """Return 1, 2 or 3, or None when the priority is missing or unknown.

    A saved snapshot may hold the number as text; the API reports that as the
    number, so it has the same priority here.
    """
    try:
        value = Decimal(str(severity).strip())
        return int(value) if value in _KNOWN_PRIORITIES else None
    except InvalidOperation:
        return None


def order_attention_items(rows: Iterable[_Row]) -> list[_Row]:
    """Return every row, most urgent first and unknown priorities last.

    Ties compare by code point over the whole row, so only fully equal rows
    are interchangeable. Rows are neither changed nor deduplicated.
    """

    def key(row: _Row) -> tuple[int, tuple[str, ...]]:
        ties = tuple(_text(row.get(column)) for column in (*_TIE_COLUMNS, "severity"))
        return -(attention_priority(row.get("severity")) or 0), ties

    return sorted(rows, key=key)


def _text(value: Any) -> str:
    return "" if value is None else str(value)
