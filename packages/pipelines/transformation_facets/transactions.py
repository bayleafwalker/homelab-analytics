"""Account transactions, cashflow marts, and category rules/overrides."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from packages.domains.finance.pipelines.category_rules import (
    add_category_rule,
    backfill_counterparty_categories,
    list_category_overrides,
    list_category_rules,
    remove_category_override,
    remove_category_rule,
    resolve_categories_bulk,
    set_category_override,
)
from packages.domains.finance.pipelines.recount import recount_once
from packages.domains.finance.pipelines.transaction_models import (
    DIM_ACCOUNT,
    DIM_COUNTERPARTY,
)
from packages.domains.finance.pipelines.transaction_recompute import (
    read_taken_back,
    recompute_transactions,
)
from packages.domains.finance.pipelines.transformation_transactions import (
    count_transactions,
    load_transactions,
    populate_counterparty_category_ids,
)
from packages.pipelines.normalization import (
    normalize_currency_code,
    normalize_timestamp_utc,
)
from packages.pipelines.runs_in_force import ImportTakenBack, taken_back_run_ids
from packages.pipelines.transformation_facets.base import TransformationFacetBase


class TransactionTransformationMixin(TransformationFacetBase):
    """Account transactions, cashflow marts, and category rules/overrides."""

    @staticmethod
    def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
        amount = row.get("amount", 0)
        if isinstance(amount, str):
            amount = Decimal(amount)
        elif isinstance(amount, float):
            amount = Decimal(str(amount))

        currency = str(row.get("currency", "")).strip()
        normalized_currency = normalize_currency_code(currency)
        direction = "income" if amount >= 0 else "expense"

        return {
            **row,
            "amount": amount,
            "booked_at_utc": normalize_timestamp_utc(row["booked_at"]),
            "currency": currency,
            "normalized_currency": normalized_currency,
            "direction": direction,
        }

    def load_transactions(
        self,
        rows: list[dict[str, Any]],
        *,
        run_id: str | None = None,
        effective_date: date | None = None,
        source_system: str | None = None,
        batch_sha256: str | None = None,
        source_asset_id: str | None = None,
    ) -> int:
        # Resolve categories for counterparties in this batch
        counterparty_names = list({row["counterparty_name"] for row in rows})
        category_resolver = resolve_categories_bulk(self._store, counterparty_names)

        # One transaction: facts without their reconciled rows would look
        # "already promoted" after a restart and never reach the reports.
        with self._store.atomic():
            applied = read_taken_back(self._store)
            taken_back = (
                applied
                if self._run_metadata_store is None
                else taken_back_run_ids(self._run_metadata_store)
            )
            # Asked while holding the write lock: it may have been taken back
            # since it was uploaded.
            if run_id in taken_back:
                raise ImportTakenBack(run_id)
            recount_once(self._store)
            inserted, batch_id = load_transactions(
                self._store,
                rows=rows,
                normalize_row=self._normalize_row,
                record_lineage=self._record_lineage,
                dim_account=DIM_ACCOUNT,
                dim_counterparty=DIM_COUNTERPARTY,
                category_resolver=category_resolver,
                run_id=run_id,
                effective_date=effective_date,
                source_system=source_system,
                batch_sha256=batch_sha256,
                source_asset_id=source_asset_id,
            )
            recompute_transactions(
                self._store, applied ^ taken_back, taken_back, batch_id=batch_id
            )
        return inserted

    def count_transactions(self, run_id: str | None = None) -> int:
        return count_transactions(self._store, run_id=run_id)

    def _apply_categories(self) -> None:
        backfill_counterparty_categories(self._store)  # Leaves category_id empty.
        populate_counterparty_category_ids(self._store)

    def add_category_rule(
        self,
        *,
        rule_id: str,
        pattern: str,
        category: str,
        priority: int = 0,
    ) -> None:
        add_category_rule(
            self._store, rule_id=rule_id, pattern=pattern,
            category=category, priority=priority,
        )
        self._apply_categories()

    def remove_category_rule(self, *, rule_id: str) -> None:
        remove_category_rule(self._store, rule_id=rule_id)
        self._apply_categories()

    def list_category_rules(self) -> list[dict[str, Any]]:
        return list_category_rules(self._store)

    def set_category_override(
        self, *, counterparty_name: str, category: str,
    ) -> None:
        set_category_override(
            self._store, counterparty_name=counterparty_name, category=category,
        )
        self._apply_categories()

    def remove_category_override(self, *, counterparty_name: str) -> None:
        remove_category_override(self._store, counterparty_name=counterparty_name)
        self._apply_categories()

    def list_category_overrides(self) -> list[dict[str, Any]]:
        return list_category_overrides(self._store)

    def populate_counterparty_category_ids(self) -> int:
        return populate_counterparty_category_ids(self._store)
