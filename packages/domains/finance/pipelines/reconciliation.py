"""Storage of reconciled transactions; ``transaction_recompute`` fills it."""

from __future__ import annotations

from packages.domains.finance.pipelines.transaction_models import (
    FACT_TRANSACTION_CURRENT_COLUMNS,
    FACT_TRANSACTION_CURRENT_TABLE,
    TRANSACTION_ENTITY_COLUMNS,
    TRANSACTION_ENTITY_TABLE,
)
from packages.storage.duckdb_store import DuckDBStore


def ensure_entity_storage(store: DuckDBStore) -> None:
    """Create entity and current-projection tables if they do not exist."""
    store.ensure_table(TRANSACTION_ENTITY_TABLE, TRANSACTION_ENTITY_COLUMNS)
    store.ensure_table(FACT_TRANSACTION_CURRENT_TABLE, FACT_TRANSACTION_CURRENT_COLUMNS)
