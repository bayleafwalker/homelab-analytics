"""Bookings that count differently since an update, and a note that says so.

Files loaded by an earlier release are counted again by the rules of this one the
first time their rows are touched. What that changes is kept until a person has
seen it: no file was loaded or taken back, so nothing else would explain it.
"""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from collections.abc import Mapping
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from packages.domains.finance.pipelines.own_account_transfers import COUNTED_TRANSACTION_VIEW
from packages.domains.finance.pipelines.same_bookings import plan_rekeying
from packages.domains.finance.pipelines.transaction_models import (
    IMPORT_TAKEN_BACK_TABLE,
    INGEST_BATCH_TABLE,
    RECOUNT_TABLE,
    TRANSACTION_OBSERVATION_TABLE,
)
from packages.domains.finance.pipelines.transaction_recompute import (
    read_import_mark,
    read_taken_back,
    recompute_transactions,
    write_import_mark,
)
from packages.storage.duckdb_store import DuckDBStore

#: 1 once every row that was here has been counted by these rules.
_RECOUNTED = "recounted"

#: (day, account, payee, amount, currency) -> how often it counts.
_Counted = Mapping[tuple[date, str, str, Decimal, str], int]


def recount_once(store: DuckDBStore) -> None:
    """Before anything else changes the rows, so that only the update is noted."""
    if not read_import_mark(store, _RECOUNTED):
        recount(store)


def recount(store: DuckDBStore) -> bool:
    """Count what is loaded by these rules and note the difference, if any."""
    with store.atomic():
        write_import_mark(store, _RECOUNTED, 1)
        if not plan_rekeying(store).changed:
            return False
        before = _counted(store)
        recompute_transactions(store, (), read_taken_back(store))
        changes = _differences(store, before, _counted(store))
        if changes["bookings"]:
            store.insert_rows(
                RECOUNT_TABLE,
                [
                    {
                        "recount_id": uuid.uuid4().hex,
                        "made_at": datetime.now(UTC),
                        "changes_json": json.dumps(changes),
                        "seen_at": None,
                        "seen_by": None,
                    }
                ],
            )
    return True


def unseen_recounts(store: DuckDBStore) -> list[dict[str, Any]]:
    return [
        {"recount_id": str(recount_id), "made_at": made_at.isoformat(), **json.loads(changes)}
        for recount_id, made_at, changes in store.fetchall(
            f"SELECT recount_id, made_at, changes_json FROM {RECOUNT_TABLE} "
            "WHERE seen_at IS NULL ORDER BY made_at, recount_id"
        )
    ]


def recount_seen(store: DuckDBStore, recount_id: str, actor: str) -> bool:
    """False if there is no such note; who saw it first stays."""
    with store.atomic():
        store.execute(
            f"UPDATE {RECOUNT_TABLE} SET seen_at = ?, seen_by = ? "
            "WHERE recount_id = ? AND seen_at IS NULL",
            [datetime.now(UTC), actor, recount_id],
        )
        found = store.fetchall(
            f"SELECT 1 FROM {RECOUNT_TABLE} WHERE recount_id = ?", [recount_id]
        )
    return bool(found)


def _counted(store: DuckDBStore) -> _Counted:
    return {
        (day, account, payee, amount, currency): int(times)
        for day, account, payee, amount, currency, times in store.fetchall(
            f"SELECT booked_at, account_id, counterparty_name, amount, "
            f"normalized_currency, count(*) "
            f"FROM {COUNTED_TRANSACTION_VIEW} GROUP BY ALL"
        )
    }


def _differences(store: DuckDBStore, before: _Counted, after: _Counted) -> dict[str, Any]:
    changed = sorted(
        key for key in before.keys() | after.keys() if before.get(key, 0) != after.get(key, 0)
    )
    files: dict[tuple, list[str]] = defaultdict(list)
    if changed:
        for *key, run_id in store.fetchall(
            f"""
            SELECT DISTINCT ob.booked_at, ob.account_id, ob.counterparty_name, ob.amount,
                   upper(trim(ob.currency)), b.run_id
            FROM {TRANSACTION_OBSERVATION_TABLE} ob JOIN {INGEST_BATCH_TABLE} b USING (batch_id)
            WHERE ob.booked_at IN (SELECT unnest(?::DATE[])) AND b.run_id IS NOT NULL
              AND b.run_id NOT IN (SELECT run_id FROM {IMPORT_TAKEN_BACK_TABLE})
            ORDER BY ALL
            """,
            [sorted({key[0] for key in changed})],
        ):
            files[tuple(key)].append(str(run_id))
    months = {(f"{day:%Y-%m}", currency) for day, _, _, _, currency in changed}
    sums_before, sums_after = _month_sums(before), _month_sums(after)
    return {
        "bookings": [
            {
                "booked_at": key[0].isoformat(),
                "account": key[1],
                "payee": key[2],
                "amount": f"{key[3]:.2f}",
                "currency": key[4],
                "times_before": before.get(key, 0),
                "times_after": after.get(key, 0),
                "run_ids": files[key],
            }
            for key in changed
        ],
        "months": [
            {
                "month": month,
                "currency": currency,
                "income_before": f"{sums_before[month, currency][0]:.2f}",
                "income_after": f"{sums_after[month, currency][0]:.2f}",
                "expense_before": f"{sums_before[month, currency][1]:.2f}",
                "expense_after": f"{sums_after[month, currency][1]:.2f}",
            }
            for month, currency in sorted(months)
        ],
    }


def _month_sums(counted: _Counted) -> dict[tuple[str, str], list[Decimal]]:
    sums: dict[tuple[str, str], list[Decimal]] = defaultdict(lambda: [Decimal(0), Decimal(0)])
    for (day, _, _, amount, currency), times in counted.items():
        sums[f"{day:%Y-%m}", currency][0 if amount >= 0 else 1] += abs(amount) * times
    return sums
