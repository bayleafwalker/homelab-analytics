"""Uploads that were saved but never reached the reports, and finishing them.

A file is landed before it is promoted. If promotion or publication does not
happen (warehouse busy, a restart), the saved run must not block a repeat of
the same file: repeating or retrying it finishes the original run. Reporting
lineage is written only after every publication, so it marks what arrived.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

from packages.application.use_cases.ingest_promotion import (
    promote_and_publish_budgets,
    promote_and_publish_configured_csv,
    promote_and_publish_contract_prices,
    promote_and_publish_loan_repayments,
    promote_and_publish_subscription,
)
from packages.pipelines.promotion import PromotionResult, promote_run
from packages.pipelines.runs_in_force import taken_back_run_ids
from packages.storage.run_metadata import IngestionRunRecord, IngestionRunStatus

logger = logging.getLogger("homelab_analytics.api")
_LIMIT = 100_000
#: The kinds finish() can promote without any other configuration.
_BUILTIN_KINDS = frozenset(
    {"account_transactions", "subscriptions", "contract_prices", "budgets", "loan_repayments"}
)


class UnfinishedImports:
    def __init__(
        self,
        *,
        metadata_repository: Any,
        config_repository: Any,
        load_context: Callable[[IngestionRunRecord], Any],
        recovery: Callable[[IngestionRunRecord, Any], dict[str, Any]],
        service: Any,
        configured_ingestion_service: Any,
        subscription_service: Any,
        contract_price_service: Any,
        budget_service: Any,
        loan_service: Any,
        transformation_service: Any,
        registry: Any,
        promotion_handler_registry: Any,
        publish_reporting: Callable[[PromotionResult | None], None],
    ) -> None:
        self._runs = metadata_repository
        self._config = config_repository
        self._load_context = load_context
        self._recovery = recovery
        self._service = service
        self._configured = configured_ingestion_service
        self._subscriptions = subscription_service
        self._contracts = contract_price_service
        self._budgets = budget_service
        self._loans = loan_service
        self._transformation = transformation_service
        self._registry = registry
        self._handlers = promotion_handler_registry
        self._publish = publish_reporting
        self._lock = threading.Lock()

    def awaiting(self, runs: list[IngestionRunRecord]) -> set[str]:
        """Ids of the given runs whose rows have not reached the reports."""
        list_lineage = getattr(self._config, "list_source_lineage", None)
        # An import that was taken back is finished: it must not be loaded again,
        # and it does not make a later upload of the same file arrive.
        taken_back = taken_back_run_ids(self._runs)
        candidates = [
            run
            for run in runs
            if run.passed
            and run.status == IngestionRunStatus.LANDED
            and run.run_id not in taken_back
        ]
        if not candidates or list_lineage is None or self._transformation is None:
            return set()
        reached = {record.input_run_id for record in list_lineage(target_layer="reporting")}
        candidates = [run for run in candidates if run.run_id not in reached]
        if not candidates:
            return set()
        # The same file may have arrived through a later run (an earlier retry).
        arrived = {
            (run.dataset_name, run.sha256)
            for run in self._runs.list_runs(limit=_LIMIT)
            if run.run_id in reached and run.run_id not in taken_back
        }
        return {
            run.run_id
            for run in candidates
            if (run.dataset_name, run.sha256) not in arrived and self._promotable(run)
        }

    def _promotable(self, run: IngestionRunRecord) -> bool:
        context = self._load_context(run)[1]
        kind = self._recovery(run, context)["retry_kind"]
        if kind != "configured_csv" and kind not in _BUILTIN_KINDS:
            return False
        if context is None or not context.source_asset_id:
            if kind in _BUILTIN_KINDS:
                return True
            # Uploaded by binding: promotion finds the asset from the binding.
            if context is None or not (
                context.source_system_id
                and context.dataset_contract_id
                and context.column_mapping_id
            ):
                return False
            asset = self._config.find_source_asset_by_binding(
                source_system_id=context.source_system_id,
                dataset_contract_id=context.dataset_contract_id,
                column_mapping_id=context.column_mapping_id,
            )
            return asset is not None and asset.transformation_package_id is not None
        try:
            asset = self._config.get_source_asset(context.source_asset_id)
        except KeyError:
            return False
        return asset.transformation_package_id is not None

    def finish(self, run: IngestionRunRecord) -> PromotionResult | None:
        """Promote and publish the original run; safe to repeat."""
        with self._lock:
            if run.run_id not in self.awaiting([run]):
                return None
            logger.info("finishing saved upload", extra={"run_id": run.run_id})
            context = self._load_context(run)[1]
            kind = self._recovery(run, context)["retry_kind"]
            common = {
                "transformation_service": self._transformation,
                "publish_reporting": self._publish,
            }
            if kind == "account_transactions":
                promotion = promote_run(
                    run.run_id,
                    account_service=self._service,
                    transformation_service=self._transformation,
                )
                self._publish(promotion)
                return promotion
            if kind == "subscriptions":
                return promote_and_publish_subscription(
                    run.run_id, subscription_service=self._subscriptions, **common
                )
            if kind == "contract_prices":
                return promote_and_publish_contract_prices(
                    run.run_id, contract_price_service=self._contracts, **common
                )
            if kind == "budgets":
                return promote_and_publish_budgets(
                    run.run_id, budget_service=self._budgets, **common
                )
            if kind == "loan_repayments":
                return promote_and_publish_loan_repayments(
                    run.run_id, loan_service=self._loans, **common
                )
            if kind == "configured_csv":
                asset = (
                    self._config.get_source_asset(context.source_asset_id)
                    if context.source_asset_id
                    else None
                )
                return promote_and_publish_configured_csv(
                    run.run_id,
                    source_asset=asset,
                    config_repository=self._config,
                    service=self._configured,
                    registry=self._registry,
                    promotion_handler_registry=self._handlers,
                    source_system_id=context.source_system_id,
                    dataset_contract_id=context.dataset_contract_id,
                    column_mapping_id=context.column_mapping_id,
                    **common,
                )
            return None
