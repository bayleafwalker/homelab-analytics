"""The calendar's relations read from the current facts, inside a change too."""

from __future__ import annotations

from datetime import date
from typing import Any

from packages.domains.finance.pipelines.almanac_marts import (
    ACCOUNT_COVERAGE_ORDER,
    COVERAGE_SOURCE,
    TRANSACTION_SOURCE,
)
from packages.domains.finance.pipelines.own_number_links import (
    account_identity,
    pair_number_payments,
)
from packages.domains.finance.pipelines.transaction_models import (
    INGEST_BATCH_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.storage.duckdb_store import DuckDBStore


def live_coverage(store: DuckDBStore) -> list[dict[str, Any]]:
    """``mart_account_coverage`` as it would be now, inside a change too."""
    return store.fetchall_dicts(f"{COVERAGE_SOURCE} ORDER BY {ACCOUNT_COVERAGE_ORDER}")


def live_day_sums(store: DuckDBStore) -> dict[tuple[date, str], tuple[Any, Any]]:
    """Money in and out per day and currency with a booking; own moves add nothing."""
    pair_number_payments(store)
    return {
        (row["booked_at"], row["currency"]): (row["money_in"], row["money_out"])
        for row in store.fetchall_dicts(
            "SELECT booked_at, currency, "
            "coalesce(sum(amount) FILTER (WHERE amount > 0 AND NOT own_move), 0) AS money_in, "
            "coalesce(-sum(amount) FILTER (WHERE amount < 0 AND NOT own_move), 0) AS money_out "
            f"FROM ({TRANSACTION_SOURCE}) GROUP BY ALL"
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
