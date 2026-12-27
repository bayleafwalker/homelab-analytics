"""Current transactions, computed from the observations of the imports that count.

Observations are the evidence; only which transaction one belongs to can change
(``same_bookings``). Per transaction, a bank export's row before the plain rows
that are the same booking, then in the order in which the files were loaded:

- the first observation decides the booking; the first one with a description
  supplies it, together with the run the row is credited to;
- an observation with another amount or currency does not count, and marks the
  transaction ``ambiguous``.

Only transactions that the changed imports contain are computed again: rewriting
all of them makes the DuckDB file grow. A row must never be removed by its
``run_id``, because another import may hold the same transaction.
"""

from __future__ import annotations

from collections.abc import Collection
from datetime import date

from packages.domains.finance.pipelines.category_rules import resolve_categories_bulk
from packages.domains.finance.pipelines.same_bookings import (
    REKEYED_TABLE,
    rekey_observations,
)
from packages.domains.finance.pipelines.transaction_models import (
    DIM_ACCOUNT,
    DIM_COUNTERPARTY,
    FACT_TRANSACTION_CURRENT_TABLE,
    IMPORT_CHANGE_MARK_TABLE,
    IMPORT_TAKEN_BACK_TABLE,
    INGEST_BATCH_TABLE,
    TRANSACTION_ENTITY_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.domains.finance.pipelines.transformation_transactions import (
    populate_counterparty_category_ids,
)
from packages.storage.duckdb_store import DuckDBStore

#: Rows of the changed imports, whether or not they count.
_CHANGED = "recompute_changed"
#: Every observation that counts of the transactions in _CHANGED.
_COUNTED = "recompute_counted"
_BEST = "recompute_best"

_IN_FORCE = f"""
    FROM {TRANSACTION_OBSERVATION_TABLE} ob
    JOIN {INGEST_BATCH_TABLE} b USING (batch_id)
    WHERE NOT coalesce(b.run_id IN (SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE}), FALSE)
"""


def read_import_mark(store: DuckDBStore, step: str) -> int:
    """The newest change to an import that ``step`` has caught up with."""
    rows = store.fetchall(
        f"SELECT seq FROM {IMPORT_CHANGE_MARK_TABLE} WHERE step = ?", [step]
    )
    return int(rows[0][0]) if rows else 0


def write_import_mark(store: DuckDBStore, step: str, seq: int) -> None:
    store.execute(
        f"INSERT INTO {IMPORT_CHANGE_MARK_TABLE} (step, seq) VALUES (?, ?) "
        "ON CONFLICT (step) DO UPDATE SET seq = excluded.seq",
        [step, seq],
    )


def read_taken_back(store: DuckDBStore) -> frozenset[str]:
    """The imports that the current rows leave out."""
    return frozenset(
        str(row[0]) for row in store.fetchall(f"SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE}")
    )


def is_loaded(store: DuckDBStore, run_id: str) -> bool:
    """Whether the run's rows were read in. Its facts do not say: rows that an
    earlier import already had are stored under that one only."""
    return bool(
        store.fetchall(f"SELECT 1 FROM {INGEST_BATCH_TABLE} WHERE run_id = ? LIMIT 1", [run_id])
    )


def recompute_transactions(
    store: DuckDBStore,
    changed_runs: Collection[str],
    taken_back: Collection[str],
    *,
    batch_id: str | None = None,
) -> bool:
    """Recompute what ``changed_runs`` (and ``batch_id``) contain, in one transaction.

    Also what other rows have become or ceased to be the same booking by that;
    returns whether there were any.
    """
    with store.atomic():
        store.execute(f"DELETE FROM {IMPORT_TAKEN_BACK_TABLE}")
        store.execute(
            f"INSERT INTO {IMPORT_TAKEN_BACK_TABLE} SELECT unnest(?::VARCHAR[])",
            [sorted(taken_back)],
        )
        rekeyed = sorted(rekey_observations(store))
        store.execute(
            f"""
            CREATE OR REPLACE TEMP TABLE {_CHANGED} AS
            SELECT DISTINCT ob.entity_key, ob.account_id, ob.counterparty_name
            FROM {TRANSACTION_OBSERVATION_TABLE} ob
            JOIN {INGEST_BATCH_TABLE} b USING (batch_id)
            WHERE list_contains(?::VARCHAR[], b.run_id) OR ob.batch_id = ?
               OR ob.entity_key IN (SELECT unnest(?::VARCHAR[]))
            UNION ALL
            -- Also those that no row has any more.
            SELECT unnest(?::VARCHAR[]), NULL, NULL
            """,
            [sorted(changed_runs), batch_id, rekeyed, rekeyed],
        )
        _recompute_current(store)
        _recompute_payees_and_accounts(store)
        for table in (_BEST, _COUNTED, _CHANGED):
            store.execute(f"DROP TABLE {table}")
    return bool(rekeyed)


def _recompute_current(store: DuckDBStore) -> None:
    store.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {_COUNTED} AS
        SELECT ob.*, b.run_id,
               ROW_NUMBER() OVER loaded AS n,
               FIRST_VALUE(ob.amount) OVER loaded AS first_amount,
               FIRST_VALUE(trim(ob.currency)) OVER loaded AS first_currency
        {_IN_FORCE}
          AND ob.entity_key IN (SELECT entity_key FROM {_CHANGED})
        WINDOW loaded AS (
            PARTITION BY ob.entity_key
            ORDER BY ob.observation_id IN (SELECT observation_id FROM {REKEYED_TABLE} WHERE paired),
                     b.landed_at, ob.batch_id, ob.row_ordinal
        )
        """
    )
    store.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {_BEST} AS
        SELECT * FROM {_COUNTED}
        WHERE amount = first_amount AND trim(currency) = first_currency
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY entity_key ORDER BY trim(coalesce(description, '')) = '', n
        ) = 1
        """
    )
    for table in (FACT_TRANSACTION_CURRENT_TABLE, TRANSACTION_ENTITY_TABLE):
        store.execute(
            f"DELETE FROM {table} WHERE entity_key IN (SELECT entity_key FROM {_CHANGED})"
        )
    store.execute(
        f"""
        INSERT INTO {FACT_TRANSACTION_CURRENT_TABLE}
            (entity_key, current_observation_id, booked_at, booked_at_utc,
             booking_month, account_id, counterparty_name, amount, currency,
             normalized_currency, description, direction, run_id, reconciled_at)
        SELECT first.entity_key, best.observation_id, first.booked_at,
               first.booked_at::TIMESTAMP AT TIME ZONE 'UTC',
               strftime(first.booked_at, '%Y-%m'),
               first.account_id, first.counterparty_name, first.amount,
               trim(first.currency), upper(trim(first.currency)),
               CASE WHEN best.n > 1 THEN trim(best.description)
                    ELSE coalesce(best.description, '') END,
               CASE WHEN first.amount >= 0 THEN 'income' ELSE 'expense' END,
               best.run_id, now()
        FROM {_COUNTED} first JOIN {_BEST} best USING (entity_key)
        WHERE first.n = 1
        """
    )
    store.execute(
        f"""
        INSERT INTO {TRANSACTION_ENTITY_TABLE}
            (entity_key, status, first_seen_batch_id, first_seen_at,
             last_seen_batch_id, last_seen_at, observation_count, current_observation_id)
        SELECT seen.*, best.observation_id
        FROM (
            SELECT entity_key,
                   CASE WHEN bool_or(amount <> first_amount OR trim(currency) <> first_currency)
                        THEN 'ambiguous' ELSE 'active' END,
                   arg_min(batch_id, n), min(observed_at),
                   arg_max(batch_id, n), max(observed_at), count(*)
            FROM {_COUNTED} GROUP BY entity_key
        ) seen JOIN {_BEST} best USING (entity_key)
        """
    )


def _recompute_payees_and_accounts(store: DuckDBStore) -> None:
    """Close what no counted row names any more, and reopen what one names again."""
    for table, column in (("dim_counterparty", "counterparty_name"), ("dim_account", "account_id")):
        store.execute(
            f"""
            UPDATE {table} SET is_current = FALSE, valid_to = ?
            WHERE is_current
              AND {column} IN (SELECT {column} FROM {_CHANGED})
              AND {column} NOT IN (SELECT ob.{column} {_IN_FORCE})
            """,
            [date.today()],
        )
    returned = [
        str(row[0])
        for row in store.fetchall(
            f"""
            SELECT DISTINCT ob.counterparty_name {_IN_FORCE}
              AND ob.counterparty_name IN (SELECT counterparty_name FROM {_CHANGED})
              AND ob.counterparty_name NOT IN (
                  SELECT counterparty_name FROM dim_counterparty WHERE is_current)
            ORDER BY 1
            """
        )
    ]
    categories = resolve_categories_bulk(store, returned)
    store.upsert_dimension_rows(
        DIM_COUNTERPARTY,
        [
            {"counterparty_name": name, "category": categories[name], "category_id": None}
            for name in returned
        ],
    )
    # As when loading: the first row of the last file decides the currency.
    store.upsert_dimension_rows(
        DIM_ACCOUNT,
        store.fetchall_dicts(
            f"""
            SELECT ob.account_id, trim(ob.currency) AS currency {_IN_FORCE}
              AND ob.account_id IN (SELECT account_id FROM {_CHANGED})
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY ob.account_id
                ORDER BY b.landed_at DESC, ob.batch_id DESC, ob.row_ordinal
            ) = 1
            ORDER BY 1
            """
        ),
    )
    populate_counterparty_category_ids(store)
