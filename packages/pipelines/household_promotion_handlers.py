from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.domains.finance.pipelines.account_transaction_service import AccountTransactionService
from packages.domains.finance.pipelines.asset_register_service import AssetRegisterService
from packages.domains.finance.pipelines.bank_references import read_bank_references
from packages.domains.finance.pipelines.budget_service import BudgetService
from packages.domains.finance.pipelines.contract_price_service import ContractPriceService
from packages.domains.finance.pipelines.loan_models import LOAN_DETAIL_COLUMNS
from packages.domains.finance.pipelines.loan_service import LoanService
from packages.domains.finance.pipelines.subscription_service import SubscriptionService
from packages.domains.utilities.pipelines.utility_bill_service import UtilityBillService
from packages.domains.utilities.pipelines.utility_usage_service import UtilityUsageService
from packages.pipelines.household_packages import (
    BuiltinTransformationPackageSpec,
    get_builtin_transformation_package_spec,
)
from packages.pipelines.imported_files import FILE_KINDS
from packages.pipelines.promotion_registry import (
    CanonicalPromotionProcessor,
    PromotionHandler,
    PromotionHandlerRegistry,
    build_canonical_promotion_handler,
    build_domain_canonical_promotion_processor,
    run_canonical_promotion,
)
from packages.pipelines.promotion_types import PromotionResult
from packages.pipelines.transformation_service import TransformationService


@dataclass(frozen=True)
class BuiltinPromotionSpec:
    package_spec: BuiltinTransformationPackageSpec
    processor: CanonicalPromotionProcessor[Any, Any]

    @property
    def publication_keys(self) -> tuple[str, ...]:
        return self.package_spec.publication_keys

    @property
    def refresh_publication_keys(self) -> tuple[str, ...]:
        return self.package_spec.refresh_publication_keys


_ACCOUNT_TRANSACTION_HEADER = {
    "booked_at",
    "account_id",
    "counterparty_name",
    "amount",
    "currency",
}
_CONTRACT_PRICE_HEADER = {
    "contract_name",
    "provider",
    "contract_type",
    "price_component",
    "billing_cycle",
    "unit_price",
    "currency",
    "valid_from",
}
_UTILITY_USAGE_HEADER = {
    "meter_id",
    "meter_name",
    "utility_type",
    "usage_start",
    "usage_end",
    "usage_quantity",
    "usage_unit",
}
_UTILITY_BILL_HEADER = {
    "meter_id",
    "meter_name",
    "utility_type",
    "billing_period_start",
    "billing_period_end",
    "billed_amount",
    "currency",
}
_ACCOUNT_TRANSACTION_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_account_transactions"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="account_transactions",
        build_runtime_service=lambda runtime: AccountTransactionService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_transactions(run_id),
        serialize_row=lambda row: {
            "booked_at": str(row.booked_at),
            "account_id": row.account_id,
            "counterparty_name": row.counterparty_name,
            "amount": str(row.amount),
            "currency": row.currency,
            "description": row.description or "",
            "provider_transaction_ref": row.provider_transaction_ref,
        },
        required_header=_ACCOUNT_TRANSACTION_HEADER,
        contract_mismatch_reason="run does not match the account-transaction canonical contract",
        before_refresh=read_bank_references,
    ),
)

_SUBSCRIPTION_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_subscriptions"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="subscriptions",
        build_runtime_service=lambda runtime: SubscriptionService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_subscriptions(run_id),
        serialize_row=FILE_KINDS["subscriptions"].serialize,
        file_kind="subscriptions",
    ),
)

_CONTRACT_PRICE_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_contract_prices"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="contract_prices",
        build_runtime_service=lambda runtime: ContractPriceService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_contract_prices(run_id),
        serialize_row=FILE_KINDS["contract_prices"].serialize,
        file_kind="contract_prices",
        required_header=_CONTRACT_PRICE_HEADER,
        contract_mismatch_reason="run does not match the contract-price canonical contract",
    ),
)

_UTILITY_USAGE_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_utility_usage"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="utility_usage",
        build_runtime_service=lambda runtime: UtilityUsageService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_utility_usage(run_id),
        serialize_row=lambda row: {
            "meter_id": row.meter_id,
            "meter_name": row.meter_name,
            "utility_type": row.utility_type,
            "location": row.location,
            "usage_start": str(row.usage_start),
            "usage_end": str(row.usage_end),
            "usage_quantity": str(row.usage_quantity),
            "usage_unit": row.usage_unit,
            "reading_source": row.reading_source,
        },
        required_header=_UTILITY_USAGE_HEADER,
        contract_mismatch_reason="run does not match the utility-usage canonical contract",
    ),
)

_UTILITY_BILL_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_utility_bills"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="utility_bills",
        build_runtime_service=lambda runtime: UtilityBillService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_utility_bills(run_id),
        serialize_row=lambda row: {
            "meter_id": row.meter_id,
            "meter_name": row.meter_name,
            "provider": row.provider,
            "utility_type": row.utility_type,
            "location": row.location,
            "billing_period_start": str(row.billing_period_start),
            "billing_period_end": str(row.billing_period_end),
            "billed_amount": str(row.billed_amount),
            "currency": row.currency,
            "billed_quantity": (
                str(row.billed_quantity) if row.billed_quantity is not None else None
            ),
            "usage_unit": row.usage_unit,
            "invoice_date": str(row.invoice_date) if row.invoice_date else None,
        },
        required_header=_UTILITY_BILL_HEADER,
        contract_mismatch_reason="run does not match the utility-bill canonical contract",
    ),
)

_BUDGET_HEADER = {
    "budget_name",
    "category",
    "period_type",
    "target_amount",
    "currency",
    "effective_from",
}
_BUDGET_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_budgets"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="budgets",
        build_runtime_service=lambda runtime: BudgetService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_budgets(run_id),
        serialize_row=FILE_KINDS["budgets"].serialize,
        file_kind="budgets",
        required_header=_BUDGET_HEADER,
        contract_mismatch_reason="run does not match the budget canonical contract",
    ),
)

_LOAN_REPAYMENT_HEADER = {
    *LOAN_DETAIL_COLUMNS,
    "loan_id",
    "repayment_date",
    "payment_amount",
    "currency",
}
_LOAN_REPAYMENT_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_loan_repayments"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="loan_repayments",
        build_runtime_service=lambda runtime: LoanService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_loan_repayments(run_id),
        serialize_row=FILE_KINDS["loan_repayments"].serialize,
        file_kind="loan_repayments",
        required_header=_LOAN_REPAYMENT_HEADER,
        contract_mismatch_reason="run does not match the loan-repayment canonical contract",
    ),
)

_ASSET_REGISTER_SPEC = BuiltinPromotionSpec(
    package_spec=get_builtin_transformation_package_spec("builtin_asset_register"),
    processor=build_domain_canonical_promotion_processor(
        domain_key="asset_register",
        build_runtime_service=lambda runtime: AssetRegisterService(
            landing_root=runtime.landing_root,
            metadata_repository=runtime.metadata_repository,
            blob_store=runtime.blob_store,
        ),
        get_run=lambda service, run_id: service.get_run(run_id),
        get_canonical_rows=lambda service, run_id: service.get_canonical_asset_register(
            run_id
        ),
        serialize_row=lambda row: {
            "asset_name": row.asset_name,
            "asset_type": row.asset_type,
            "purchase_date": str(row.purchase_date),
            "purchase_price": str(row.purchase_price),
            "currency": row.currency,
            "location": row.location,
        },
        required_header={
            "asset_name",
            "asset_type",
            "purchase_date",
            "purchase_price",
            "currency",
            "location",
        },
        contract_mismatch_reason="run does not match the asset-register canonical contract",
    ),
)

_BUILTIN_PROMOTION_SPECS = (
    _ACCOUNT_TRANSACTION_SPEC,
    _SUBSCRIPTION_SPEC,
    _CONTRACT_PRICE_SPEC,
    _UTILITY_USAGE_SPEC,
    _UTILITY_BILL_SPEC,
    _BUDGET_SPEC,
    _LOAN_REPAYMENT_SPEC,
    _ASSET_REGISTER_SPEC,
)


def _promote_with_spec(
    run_id: str,
    *,
    service: Any,
    transformation_service: TransformationService,
    spec: BuiltinPromotionSpec,
) -> PromotionResult:
    return run_canonical_promotion(
        run_id,
        service=service,
        transformation_service=transformation_service,
        processor=spec.processor,
        publication_keys=spec.publication_keys,
        refresh_publication_keys=spec.refresh_publication_keys,
    )


def promote_run(
    run_id: str,
    *,
    account_service: AccountTransactionService,
    transformation_service: TransformationService,
) -> PromotionResult:
    return _promote_with_spec(
        run_id,
        service=account_service,
        transformation_service=transformation_service,
        spec=_ACCOUNT_TRANSACTION_SPEC,
    )


def promote_subscription_run(
    run_id: str,
    *,
    subscription_service: SubscriptionService,
    transformation_service: TransformationService,
) -> PromotionResult:
    return _promote_with_spec(
        run_id,
        service=subscription_service,
        transformation_service=transformation_service,
        spec=_SUBSCRIPTION_SPEC,
    )


def promote_contract_price_run(
    run_id: str,
    *,
    contract_price_service: ContractPriceService,
    transformation_service: TransformationService,
) -> PromotionResult:
    return _promote_with_spec(
        run_id,
        service=contract_price_service,
        transformation_service=transformation_service,
        spec=_CONTRACT_PRICE_SPEC,
    )


def promote_utility_usage_run(
    run_id: str,
    *,
    utility_usage_service: UtilityUsageService,
    transformation_service: TransformationService,
) -> PromotionResult:
    return _promote_with_spec(
        run_id,
        service=utility_usage_service,
        transformation_service=transformation_service,
        spec=_UTILITY_USAGE_SPEC,
    )


def promote_utility_bill_run(
    run_id: str,
    *,
    utility_bill_service: UtilityBillService,
    transformation_service: TransformationService,
) -> PromotionResult:
    return _promote_with_spec(
        run_id,
        service=utility_bill_service,
        transformation_service=transformation_service,
        spec=_UTILITY_BILL_SPEC,
    )


_BUILTIN_PROMOTION_HANDLERS = {
    spec.package_spec.handler_key: build_canonical_promotion_handler(
        handler_key=spec.package_spec.handler_key,
        default_publications=spec.package_spec.publication_keys,
        refresh_publication_keys=spec.package_spec.refresh_publication_keys,
        processor=spec.processor,
    )
    for spec in _BUILTIN_PROMOTION_SPECS
}

# Homelab handler: Sprint A loads data directly via TransformationService.load_service_health()
# etc. File-based promotion is deferred to a later sprint with a HomelabIngestionService.
_homelab_pkg = get_builtin_transformation_package_spec("builtin_homelab")


def _homelab_runner(runtime: Any) -> Any:  # type: ignore[return]
    raise ValueError(
        "Homelab file-based promotion is not yet implemented. "
        "Load homelab data via TransformationService.load_service_health(), "
        "load_backup_runs(), load_storage_sensors(), or load_workload_sensors()."
    )


_BUILTIN_PROMOTION_HANDLERS["homelab"] = PromotionHandler(
    handler_key="homelab",
    default_publications=_homelab_pkg.publication_keys,
    supported_publications=_homelab_pkg.publication_keys,
    runner=_homelab_runner,
)


def register_builtin_promotion_handlers(
    registry: PromotionHandlerRegistry,
) -> None:
    for handler in _BUILTIN_PROMOTION_HANDLERS.values():
        registry.register(handler)


def promote_budget_run(
    run_id: str,
    *,
    budget_service: BudgetService,
    transformation_service: TransformationService,
) -> PromotionResult:
    return _promote_with_spec(
        run_id,
        service=budget_service,
        transformation_service=transformation_service,
        spec=_BUDGET_SPEC,
    )


def promote_loan_repayment_run(
    run_id: str,
    *,
    loan_service: LoanService,
    transformation_service: TransformationService,
) -> PromotionResult:
    return _promote_with_spec(
        run_id,
        service=loan_service,
        transformation_service=transformation_service,
        spec=_LOAN_REPAYMENT_SPEC,
    )


def get_builtin_promotion_handler(handler_key: str) -> PromotionHandler:
    try:
        return _BUILTIN_PROMOTION_HANDLERS[handler_key]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported built-in transformation package handler: {handler_key}"
        ) from exc
