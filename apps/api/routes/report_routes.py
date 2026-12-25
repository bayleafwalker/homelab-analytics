from __future__ import annotations

from datetime import date
from typing import Any, Callable, Literal, cast

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, ValidationError

import packages.application.use_cases.category_management as category_management
from apps.api.response_models import (
    build_object_response_model,
    build_row_model,
    build_row_union_type,
    build_rows_response_model,
)
from packages.application.use_cases.assessment_source_check import (
    AssessmentSourceCheckView,
    AssessmentsStoppedView,
    assessments_stopped,
    list_source_checks,
)
from packages.application.use_cases.domain_cards import DomainCard, compose_domain_cards
from packages.domains.finance.pipelines.account_transaction_service import AccountTransactionService
from packages.domains.finance.pipelines.cashflow_map import (
    build_cashflow_map,
    cashflow_map_window,
)
from packages.domains.finance.pipelines.category_rules import (
    CATEGORY_OVERRIDE_COLUMNS,
    CATEGORY_RULE_COLUMNS,
)
from packages.domains.finance.pipelines.spend_heatmap import (
    DEFAULT_WINDOW_DAYS,
    MAX_WINDOW_DAYS,
    build_spend_heatmap,
    spend_heatmap_mart_range,
)
from packages.domains.finance.pipelines.transaction_models import TRANSFORMATION_AUDIT_COLUMNS
from packages.domains.overview.pipelines.attention_priority import order_attention_items
from packages.domains.utilities.battery_plan_decision import BATTERY_PLAN_DECISION
from packages.pipelines.household_reporting import (
    CURRENT_DIMENSION_RELATIONS,
    PUBLICATION_RELATIONS,
)
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.reporting_snapshots import (
    is_legacy_denomination_snapshot,
    is_reference_month,
    project_snapshot_rows,
)
from packages.pipelines.transformation_service import TransformationService
from packages.platform.capability_types import CapabilityPack
from packages.shared.extensions import ExtensionRegistry


class PublicationSnapshotModel(BaseModel):
    """Which dated snapshot an as-of read was served from."""

    publication_key: str
    reference_month: str
    captured_at: str
    run_id: str | None = None
    row_count: int
    # True when the snapshot predates a change to the publication's columns
    # and its rows were fitted to the current ones: ``missing_columns`` read
    # as null, ``dropped_columns`` are left out, and ``incompatible_columns``
    # held values the current column type no longer accepts (now null).
    projected: bool = False
    # Files that counted when it was made and have since been taken back.
    taken_back_files: list[str] = []
    missing_columns: list[str] = []
    dropped_columns: list[str] = []
    incompatible_columns: list[str] = []


AsOfStatus = Literal["current", "snapshot", "no_history", "legacy_denomination_unavailable"]

# Extra response fields of the publications that keep dated snapshots.
# ``as_of_status`` is "current" for a plain read, "snapshot" when rows come
# from the snapshot for ``as_of``, and "no_history" when none exists for that
# month (rows are then empty, never today's rows). "legacy_denomination_unavailable"
# means a snapshot exists but predates currency-separated publications: its
# monetary amounts have no known denomination, so no rows are returned (the
# snapshot metadata still identifies it). It is distinct from a valid empty
# snapshot ("snapshot" with no rows) and from "no_history".
AS_OF_RESPONSE_FIELDS: dict[str, tuple[Any, Any]] = {
    "as_of": (str | None, None),
    "as_of_status": (AsOfStatus, "current"),
    "snapshot": (PublicationSnapshotModel | None, None),
}

AS_OF_QUERY = Query(
    None,
    description=(
        "YYYY-MM. Return the publication as it was published when this was the "
        "newest published month (dated snapshot), or as_of_status=no_history."
    ),
)


def _pascal_case(value: str) -> str:
    return "".join(part.title() for part in value.replace("-", "_").split("_"))


def _row_model(model_name: str, relation_name: str):
    return build_row_model(model_name, PUBLICATION_RELATIONS[relation_name].columns)


# Snapshotted publications serve rows captured under older mart columns. Those
# rows are projected onto the current columns (see ``_rows_as_of``), so a
# column added since reads as null; the snapshot row model allows that.
SNAPSHOT_ROW_MODELS: dict[str, type[BaseModel]] = {}


def _as_of_row_type(relation_name: str, row_model: type[BaseModel]) -> Any:
    """Rows of a current read, or of a snapshot projected onto today's columns."""
    snapshot_name = row_model.__name__.removesuffix("Row") + "SnapshotRow"
    snapshot_model = build_row_model(
        snapshot_name, PUBLICATION_RELATIONS[relation_name].columns, nullable=True
    )
    SNAPSHOT_ROW_MODELS[relation_name] = snapshot_model
    return build_row_union_type([row_model, snapshot_model])


MONTHLY_CASHFLOW_ROW_MODEL = _row_model("MonthlyCashflowRow", "mart_monthly_cashflow")
MONTHLY_CASHFLOW_BY_COUNTERPARTY_ROW_MODEL = _row_model(
    "MonthlyCashflowByCounterpartyRow",
    "mart_monthly_cashflow_by_counterparty",
)
UTILITY_COST_SUMMARY_ROW_MODEL = build_row_model(
    "UtilityCostSummaryRow",
    [
        ("period", "VARCHAR NOT NULL"),
        ("period_start", "DATE NOT NULL"),
        ("period_end", "DATE NOT NULL"),
        ("meter_id", "VARCHAR NOT NULL"),
        ("meter_name", "VARCHAR NOT NULL"),
        ("utility_type", "VARCHAR NOT NULL"),
        ("usage_quantity", "DECIMAL(18,4) NOT NULL"),
        ("usage_unit", "VARCHAR"),
        ("billed_amount", "DECIMAL(18,4) NOT NULL"),
        ("currency", "VARCHAR"),
        ("unit_cost", "DECIMAL(18,4)"),
        ("bill_count", "INTEGER NOT NULL"),
        ("usage_record_count", "INTEGER NOT NULL"),
        ("coverage_status", "VARCHAR NOT NULL"),
    ],
)
SPEND_BY_CATEGORY_MONTHLY_ROW_MODEL = _row_model(
    "SpendByCategoryMonthlyRow",
    "mart_spend_by_category_monthly",
)
RECENT_LARGE_TRANSACTIONS_ROW_MODEL = _row_model(
    "RecentLargeTransactionsRow",
    "mart_recent_large_transactions",
)
ACCOUNT_BALANCE_TREND_ROW_MODEL = _row_model(
    "AccountBalanceTrendRow",
    "mart_account_balance_trend",
)
TRANSACTION_ANOMALIES_ROW_MODEL = _row_model(
    "TransactionAnomaliesRow",
    "mart_transaction_anomalies_current",
)
UPCOMING_FIXED_COSTS_ROW_MODEL = _row_model(
    "UpcomingFixedCostsRow",
    "mart_upcoming_fixed_costs_30d",
)
BATTERY_PLAN_OUTCOME_ROW_MODEL = _row_model(
    "BatteryPlanOutcomeRow",
    "mart_battery_plan_outcome",
)
BATTERY_PLAN_OUTCOME_VALUE_ROW_MODEL = _row_model(
    "BatteryPlanOutcomeValueRow",
    "mart_battery_plan_outcome_values",
)
UTILITY_COST_TREND_ROW_MODEL = _row_model(
    "UtilityCostTrendRow",
    "mart_utility_cost_trend_monthly",
)
USAGE_VS_PRICE_ROW_MODEL = _row_model(
    "UsageVsPriceRow",
    "mart_usage_vs_price_summary",
)
CONTRACT_REVIEW_CANDIDATES_ROW_MODEL = _row_model(
    "ContractReviewCandidatesRow",
    "mart_contract_review_candidates",
)
CONTRACT_RENEWAL_WATCHLIST_ROW_MODEL = _row_model(
    "ContractRenewalWatchlistRow",
    "mart_contract_renewal_watchlist",
)
BUDGET_VARIANCE_ROW_MODEL = _row_model("BudgetVarianceRow", "mart_budget_variance")
BUDGET_ENVELOPE_DRIFT_ROW_MODEL = _row_model(
    "BudgetEnvelopeDriftRow",
    "mart_budget_envelope_drift",
)
BUDGET_PROGRESS_ROW_MODEL = _row_model(
    "BudgetProgressCurrentRow",
    "mart_budget_progress_current",
)
LOAN_OVERVIEW_ROW_MODEL = _row_model("LoanOverviewRow", "mart_loan_overview")
LOAN_SCHEDULE_ROW_MODEL = _row_model("LoanScheduleProjectedRow", "mart_loan_schedule_projected")
LOAN_VARIANCE_ROW_MODEL = _row_model("LoanRepaymentVarianceRow", "mart_loan_repayment_variance")
HOUSEHOLD_COST_MODEL_ROW_MODEL = _row_model(
    "HouseholdCostModelRow",
    "mart_household_cost_model",
)
COST_TREND_ROW_MODEL = _row_model("CostTrend12MRow", "mart_cost_trend_12m")
HOUSEHOLD_OVERVIEW_ROW_MODEL = _row_model("HouseholdOverviewRow", "mart_household_overview")
HOMELAB_ROI_ROW_MODEL = _row_model("HomelabRoiRow", "mart_homelab_roi")
ATTENTION_ITEMS_ROW_MODEL = _row_model("AttentionItemRow", "mart_open_attention_items")
RECENT_CHANGES_ROW_MODEL = _row_model(
    "RecentSignificantChangeRow",
    "mart_recent_significant_changes",
)
OPERATING_BASELINE_ROW_MODEL = _row_model(
    "CurrentOperatingBaselineRow",
    "mart_current_operating_baseline",
)
AFFORDABILITY_RATIOS_ROW_MODEL = _row_model(
    "AffordabilityRatiosRow",
    "mart_affordability_ratios",
)
RECURRING_COST_BASELINE_ROW_MODEL = _row_model(
    "RecurringCostBaselineRow",
    "mart_recurring_cost_baseline",
)
CATEGORY_RULE_ROW_MODEL = build_row_model("CategoryRuleRow", CATEGORY_RULE_COLUMNS)
CATEGORY_OVERRIDE_ROW_MODEL = build_row_model("CategoryOverrideRow", CATEGORY_OVERRIDE_COLUMNS)
TRANSFORMATION_AUDIT_ROW_MODEL = build_row_model(
    "TransformationAuditRow",
    TRANSFORMATION_AUDIT_COLUMNS,
)

CURRENT_DIMENSION_ROW_MODELS = {
    dimension_name: build_row_model(
        f"{_pascal_case(dimension_name)}Row",
        PUBLICATION_RELATIONS[relation_name].columns,
    )
    for dimension_name, relation_name in CURRENT_DIMENSION_RELATIONS.items()
}
CURRENT_DIMENSION_ROW_UNION = build_row_union_type(
    tuple(CURRENT_DIMENSION_ROW_MODELS.values())
)

MONTHLY_CASHFLOW_RESPONSE_MODEL = build_rows_response_model(
    "MonthlyCashflowResponse",
    MONTHLY_CASHFLOW_ROW_MODEL,
    {"from_month": (str | None, None), "to_month": (str | None, None)},
)
UTILITY_COST_SUMMARY_RESPONSE_MODEL = build_rows_response_model(
    "UtilityCostSummaryResponse",
    UTILITY_COST_SUMMARY_ROW_MODEL,
    {
        "utility_type": (str | None, None),
        "meter_id": (str | None, None),
        "from_period": (str | None, None),
        "to_period": (str | None, None),
        "granularity": (str, "month"),
    },
)
CURRENT_DIMENSION_RESPONSE_MODEL = build_rows_response_model(
    "CurrentDimensionResponse",
    CURRENT_DIMENSION_ROW_UNION,
    {"dimension": (str, ...)},
)
MONTHLY_CASHFLOW_BY_COUNTERPARTY_RESPONSE_MODEL = build_rows_response_model(
    "MonthlyCashflowByCounterpartyResponse",
    MONTHLY_CASHFLOW_BY_COUNTERPARTY_ROW_MODEL,
    {
        "from_month": (str | None, None),
        "to_month": (str | None, None),
        "counterparty": (str | None, None),
    },
)
SUBSCRIPTION_SUMMARY_RESPONSE_MODEL = build_rows_response_model(
    "SubscriptionSummaryResponse",
    _as_of_row_type(
        "mart_subscription_summary",
        build_row_model(
            "SubscriptionSummaryRow", PUBLICATION_RELATIONS["mart_subscription_summary"].columns
        ),
    ),
    {"status": (str | None, None), "currency": (str | None, None), **AS_OF_RESPONSE_FIELDS},
)
CONTRACT_PRICE_CURRENT_RESPONSE_MODEL = build_rows_response_model(
    "ContractPriceCurrentResponse",
    build_row_model(
        "ContractPriceCurrentRow",
        PUBLICATION_RELATIONS["mart_contract_price_current"].columns,
    ),
    {"contract_type": (str | None, None), "status": (str | None, None)},
)
ELECTRICITY_PRICE_CURRENT_RESPONSE_MODEL = build_rows_response_model(
    "ElectricityPriceCurrentResponse",
    build_row_model(
        "ElectricityPriceCurrentRow",
        PUBLICATION_RELATIONS["mart_electricity_price_current"].columns,
    ),
)
TRANSFORMATION_AUDIT_RESPONSE_MODEL = build_rows_response_model(
    "TransformationAuditResponse",
    TRANSFORMATION_AUDIT_ROW_MODEL,
)
SPEND_BY_CATEGORY_RESPONSE_MODEL = build_rows_response_model(
    "SpendByCategoryMonthlyResponse",
    SPEND_BY_CATEGORY_MONTHLY_ROW_MODEL,
)
RECENT_LARGE_TRANSACTIONS_RESPONSE_MODEL = build_rows_response_model(
    "RecentLargeTransactionsResponse",
    RECENT_LARGE_TRANSACTIONS_ROW_MODEL,
)
ACCOUNT_BALANCE_TREND_RESPONSE_MODEL = build_rows_response_model(
    "AccountBalanceTrendResponse",
    ACCOUNT_BALANCE_TREND_ROW_MODEL,
)
TRANSACTION_ANOMALIES_RESPONSE_MODEL = build_rows_response_model(
    "TransactionAnomaliesResponse",
    TRANSACTION_ANOMALIES_ROW_MODEL,
)
UPCOMING_FIXED_COSTS_RESPONSE_MODEL = build_rows_response_model(
    "UpcomingFixedCostsResponse",
    UPCOMING_FIXED_COSTS_ROW_MODEL,
)
BATTERY_PLAN_OUTCOME_RESPONSE_MODEL = build_rows_response_model(
    "BatteryPlanOutcomeResponse",
    BATTERY_PLAN_OUTCOME_ROW_MODEL,
    {
        "decision_month": (str | None, None),
        "decision": (dict[str, Any], ...),
        "values": (list[BATTERY_PLAN_OUTCOME_VALUE_ROW_MODEL], ...),  # type: ignore[valid-type]
        "publication_keys": (list[str], ...),
        "source_checks": (list[AssessmentSourceCheckView], ...),
        "assessments_stopped": (AssessmentsStoppedView | None, None),
    },
)
UTILITY_COST_TREND_RESPONSE_MODEL = build_rows_response_model(
    "UtilityCostTrendResponse",
    UTILITY_COST_TREND_ROW_MODEL,
    {"utility_type": (str | None, None)},
)
USAGE_VS_PRICE_RESPONSE_MODEL = build_rows_response_model(
    "UsageVsPriceResponse",
    USAGE_VS_PRICE_ROW_MODEL,
    {"utility_type": (str | None, None)},
)
CONTRACT_REVIEW_CANDIDATES_RESPONSE_MODEL = build_rows_response_model(
    "ContractReviewCandidatesResponse",
    CONTRACT_REVIEW_CANDIDATES_ROW_MODEL,
)
CONTRACT_RENEWAL_WATCHLIST_RESPONSE_MODEL = build_rows_response_model(
    "ContractRenewalWatchlistResponse",
    CONTRACT_RENEWAL_WATCHLIST_ROW_MODEL,
)
BUDGET_VARIANCE_RESPONSE_MODEL = build_rows_response_model(
    "BudgetVarianceResponse",
    BUDGET_VARIANCE_ROW_MODEL,
)
BUDGET_ENVELOPE_DRIFT_RESPONSE_MODEL = build_rows_response_model(
    "BudgetEnvelopeDriftResponse",
    BUDGET_ENVELOPE_DRIFT_ROW_MODEL,
)
BUDGET_PROGRESS_RESPONSE_MODEL = build_rows_response_model(
    "BudgetProgressResponse",
    BUDGET_PROGRESS_ROW_MODEL,
)
LOAN_OVERVIEW_RESPONSE_MODEL = build_rows_response_model(
    "LoanOverviewResponse",
    LOAN_OVERVIEW_ROW_MODEL,
)
LOAN_SCHEDULE_RESPONSE_MODEL = build_rows_response_model(
    "LoanScheduleResponse",
    LOAN_SCHEDULE_ROW_MODEL,
    {"loan_id": (str, ...)},
)
LOAN_VARIANCE_RESPONSE_MODEL = build_rows_response_model(
    "LoanVarianceResponse",
    LOAN_VARIANCE_ROW_MODEL,
    {"loan_id": (str | None, None)},
)
HOUSEHOLD_COST_MODEL_RESPONSE_MODEL = build_rows_response_model(
    "HouseholdCostModelResponse",
    HOUSEHOLD_COST_MODEL_ROW_MODEL,
    {"period_label": (str | None, None), "cost_type": (str | None, None)},
)
COST_TREND_RESPONSE_MODEL = build_rows_response_model(
    "CostTrendResponse",
    COST_TREND_ROW_MODEL,
)
HOUSEHOLD_OVERVIEW_RESPONSE_MODEL = build_rows_response_model(
    "HouseholdOverviewResponse",
    _as_of_row_type("mart_household_overview", HOUSEHOLD_OVERVIEW_ROW_MODEL),
    AS_OF_RESPONSE_FIELDS,
)
HOMELAB_ROI_RESPONSE_MODEL = build_rows_response_model(
    "HomelabRoiResponse",
    HOMELAB_ROI_ROW_MODEL,
)
ATTENTION_ITEMS_RESPONSE_MODEL = build_rows_response_model(
    "AttentionItemsResponse",
    _as_of_row_type("mart_open_attention_items", ATTENTION_ITEMS_ROW_MODEL),
    AS_OF_RESPONSE_FIELDS,
)
RECENT_CHANGES_RESPONSE_MODEL = build_rows_response_model(
    "RecentChangesResponse",
    _as_of_row_type("mart_recent_significant_changes", RECENT_CHANGES_ROW_MODEL),
    AS_OF_RESPONSE_FIELDS,
)
OPERATING_BASELINE_RESPONSE_MODEL = build_rows_response_model(
    "OperatingBaselineResponse",
    OPERATING_BASELINE_ROW_MODEL,
)
AFFORDABILITY_RATIOS_RESPONSE_MODEL = build_rows_response_model(
    "AffordabilityRatiosResponse",
    _as_of_row_type("mart_affordability_ratios", AFFORDABILITY_RATIOS_ROW_MODEL),
    AS_OF_RESPONSE_FIELDS,
)
RECURRING_COST_BASELINE_RESPONSE_MODEL = build_rows_response_model(
    "RecurringCostBaselineResponse",
    _as_of_row_type("mart_recurring_cost_baseline", RECURRING_COST_BASELINE_ROW_MODEL),
    AS_OF_RESPONSE_FIELDS,
)
CATEGORY_RULES_RESPONSE_MODEL = build_rows_response_model(
    "CategoryRulesResponse",
    CATEGORY_RULE_ROW_MODEL,
)
CATEGORY_OVERRIDES_RESPONSE_MODEL = build_rows_response_model(
    "CategoryOverridesResponse",
    CATEGORY_OVERRIDE_ROW_MODEL,
)
CATEGORY_RULE_CREATE_RESPONSE_MODEL = CATEGORY_RULE_ROW_MODEL
CATEGORY_OVERRIDE_CREATE_RESPONSE_MODEL = CATEGORY_OVERRIDE_ROW_MODEL
CATEGORY_DELETE_RESPONSE_MODEL = build_object_response_model(
    "CategoryDeleteResponse",
    {"status": (str, ...), "rule_id": (str, ...)},
)
CATEGORY_OVERRIDE_DELETE_RESPONSE_MODEL = build_object_response_model(
    "CategoryOverrideDeleteResponse",
    {"status": (str, ...), "counterparty_name": (str, ...)},
)
EXTENSION_REPORT_RESPONSE_MODEL = build_object_response_model(
    "ExtensionReportResponse",
    {"result": (Any, ...)},
)


class CashflowMapTrendPoint(BaseModel):
    month: str
    amount: str


class CashflowMapNode(BaseModel):
    id: str
    label: str
    column: int
    kind: str
    amount: str
    share: float
    transaction_count: int
    members: list[str]
    trend: list[CashflowMapTrendPoint]


class CashflowMapLink(BaseModel):
    source: str
    target: str
    amount: str


class CashflowMapTransfer(BaseModel):
    # Either side is empty when it is not an imported transaction.
    expense_account: str | None
    income_account: str | None
    expense_booked_at: date | None
    income_booked_at: date | None
    amount: str
    # How the two sides are known to be one move.
    link_kind: str | None = None


class CashflowMapDisclosure(BaseModel):
    code: str
    severity: str
    message: str


class CashflowMapTotals(BaseModel):
    income: str
    expense: str
    net: str
    mapped_income: str
    mapped_expense: str
    kept: str
    drawn_from_savings: str
    # Moves between own accounts, which income and expense leave out: each
    # transfer once, then the part that arrived and the part that left in the
    # month (they differ when a transfer crosses the end of the month).
    transfers: str
    transfers_in: str
    transfers_out: str


class CashflowMapProvenance(BaseModel):
    publications: list[str]
    data_through: str | None
    transaction_count: int


class CashflowMapResponse(BaseModel):
    month: str | None
    months_available: list[str]
    previous_month: str | None
    next_month: str | None
    currency: str | None
    include_transfers: bool
    grouping: str
    totals: CashflowMapTotals
    nodes: list[CashflowMapNode]
    links: list[CashflowMapLink]
    transfers: list[CashflowMapTransfer]
    disclosures: list[CashflowMapDisclosure]
    provenance: CashflowMapProvenance


class SpendHeatmapTotals(BaseModel):
    expense: str
    timed_expense: str
    untimed_expense: str
    transaction_count: int
    timed_count: int
    untimed_count: int
    active_days: int


class SpendHeatmapResponse(BaseModel):
    window_days: int
    window_start: str | None
    window_end: str | None
    data_through: str | None
    currency: str | None
    # Every currency present in the mart; request one with ?currency=<code>.
    currencies: list[str] = Field(default_factory=list)
    hour_basis: str
    timezone: str = Field(
        description=(
            "IANA zone the hour columns, weekdays and window dates are on "
            "(HOMELAB_ANALYTICS_HOUSEHOLD_TIMEZONE)."
        )
    )
    day_labels: list[str]
    cells: list[list[str]]
    counts: list[list[int]]
    untimed: list[str]
    untimed_counts: list[int]
    max_cell: str
    max_untimed: str
    coverage: str
    totals: SpendHeatmapTotals
    publications: list[str]


def _null_incompatible_values(relation_name: str, rows: list[dict[str, Any]]) -> list[str]:
    """Null values a snapshot holds that the current column type rejects.

    Returns the affected columns. Rows are changed in place.
    """
    model = SNAPSHOT_ROW_MODELS.get(relation_name)
    if model is None:
        return []
    incompatible: set[str] = set()
    for row in rows:
        try:
            model.model_validate(row)
        except ValidationError as error:
            for detail in error.errors():
                column = detail["loc"][0] if detail["loc"] else None
                if isinstance(column, str) and column in row:
                    row[column] = None
                    incompatible.add(column)
    return sorted(incompatible)


class DomainCardsResponse(BaseModel):
    cards: list[DomainCard]


def register_report_routes(
    app: FastAPI,
    *,
    service: AccountTransactionService,
    registry: ExtensionRegistry,
    transformation_service: TransformationService | None,
    resolved_reporting_service: ReportingService | None,
    to_jsonable: Callable[[Any], Any],
    household_timezone: str = "UTC",
    capability_packs: tuple[CapabilityPack, ...] = (),
    control_plane_store: object | None = None,
) -> None:
    @app.get("/reports/domain-cards", response_model=DomainCardsResponse)
    async def get_domain_cards() -> DomainCardsResponse:
        return DomainCardsResponse(cards=compose_domain_cards(capability_packs, resolved_reporting_service))

    def _rows_as_of(
        relation_name: str,
        as_of: str | None,
        current_rows: Callable[[], list[dict[str, Any]]],
        row_filter: Callable[[dict[str, Any]], bool] | None = None,
        snapshot_order: Callable[[list[dict[str, Any]]], list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        if as_of is None:
            return {
                "rows": to_jsonable(current_rows()),
                "as_of": None,
                "as_of_status": "current",
                "snapshot": None,
            }
        if not is_reference_month(as_of):
            raise HTTPException(status_code=400, detail="as_of must be YYYY-MM")
        snapshot = resolved_reporting_service.get_publication_snapshot(relation_name, as_of)
        if snapshot is None:
            return {"rows": [], "as_of": as_of, "as_of_status": "no_history", "snapshot": None}
        if is_legacy_denomination_snapshot(relation_name, snapshot):
            return {
                "rows": [],
                "as_of": as_of,
                "as_of_status": "legacy_denomination_unavailable",
                "snapshot": {
                    **snapshot.metadata(),
                    "projected": False,
                    "missing_columns": [],
                    "dropped_columns": [],
                    "incompatible_columns": [],
                },
            }
        rows = [row for row in snapshot.rows if row_filter is None or row_filter(row)]
        projection = project_snapshot_rows(
            rows, [name for name, _ in PUBLICATION_RELATIONS[relation_name].columns]
        )
        incompatible = _null_incompatible_values(relation_name, projection.rows)
        return {
            "rows": snapshot_order(projection.rows) if snapshot_order else projection.rows,
            "as_of": as_of,
            "as_of_status": "snapshot",
            "snapshot": {
                **snapshot.metadata(),
                "taken_back_files": resolved_reporting_service.snapshot_taken_back_files(
                    snapshot
                ),
                "projected": projection.projected or bool(incompatible),
                "missing_columns": list(projection.missing_columns),
                "dropped_columns": list(projection.dropped_columns),
                "incompatible_columns": incompatible,
            },
        }

    @app.get("/reports/monthly-cashflow", response_model=MONTHLY_CASHFLOW_RESPONSE_MODEL)
    async def get_monthly_cashflow(
        from_month: str | None = None,
        to_month: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Monthly cashflow reporting requires a transformation service.",
            )
        rows = resolved_reporting_service.get_monthly_cashflow(
            from_month=from_month,
            to_month=to_month,
        )
        return {
            "rows": to_jsonable(rows),
            "from_month": from_month,
            "to_month": to_month,
        }

    @app.get("/reports/utility-cost-summary", response_model=UTILITY_COST_SUMMARY_RESPONSE_MODEL)
    async def get_utility_cost_summary(
        utility_type: str | None = None,
        meter_id: str | None = None,
        from_period: date | None = None,
        to_period: date | None = None,
        granularity: str = "month",
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Utility cost reporting requires a transformation service.",
            )
        rows = resolved_reporting_service.get_utility_cost_summary(
            utility_type=utility_type,
            meter_id=meter_id,
            from_period=from_period,
            to_period=to_period,
            granularity=granularity,
        )
        return {
            "rows": to_jsonable(rows),
            "utility_type": utility_type,
            "meter_id": meter_id,
            "from_period": from_period.isoformat() if from_period else None,
            "to_period": to_period.isoformat() if to_period else None,
            "granularity": granularity,
        }

    @app.get(
        "/reports/current-dimensions/{dimension_name}",
        response_model=CURRENT_DIMENSION_RESPONSE_MODEL,
    )
    async def get_current_dimension_report(dimension_name: str) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Current-dimension reporting is not configured.",
            )
        return {
            "dimension": dimension_name,
            "rows": to_jsonable(
                resolved_reporting_service.get_current_dimension_rows(dimension_name)
            ),
        }

    @app.get(
        "/reports/monthly-cashflow-by-counterparty",
        response_model=MONTHLY_CASHFLOW_BY_COUNTERPARTY_RESPONSE_MODEL,
    )
    async def get_monthly_cashflow_by_counterparty(
        from_month: str | None = None,
        to_month: str | None = None,
        counterparty: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Counterparty cashflow reporting requires a transformation service.",
            )
        rows = resolved_reporting_service.get_monthly_cashflow_by_counterparty(
            from_month=from_month,
            to_month=to_month,
            counterparty_name=counterparty,
        )
        return {
            "rows": to_jsonable(rows),
            "from_month": from_month,
            "to_month": to_month,
            "counterparty": counterparty,
        }

    @app.get("/reports/subscription-summary", response_model=SUBSCRIPTION_SUMMARY_RESPONSE_MODEL)
    async def get_subscription_summary(
        status: str | None = None,
        currency: str | None = None,
        as_of: str | None = AS_OF_QUERY,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Subscription reporting requires a transformation service.",
            )
        reporting = resolved_reporting_service
        payload = _rows_as_of(
            "mart_subscription_summary",
            as_of,
            lambda: reporting.get_subscription_summary(status=status, currency=currency),
            lambda row: (status is None or row.get("status") == status)
            and (currency is None or row.get("currency") == currency),
        )
        return {**payload, "status": status, "currency": currency}

    @app.get("/reports/contract-prices", response_model=CONTRACT_PRICE_CURRENT_RESPONSE_MODEL)
    async def get_contract_price_current(
        contract_type: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Contract-price reporting requires a transformation service.",
            )
        return {
            "rows": to_jsonable(
                resolved_reporting_service.get_contract_price_current(
                    contract_type=contract_type,
                    status=status,
                )
            ),
            "contract_type": contract_type,
            "status": status,
        }

    @app.get(
        "/reports/electricity-prices",
        response_model=ELECTRICITY_PRICE_CURRENT_RESPONSE_MODEL,
    )
    async def get_electricity_price_current() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Electricity price reporting requires a transformation service.",
            )
        return {
            "rows": to_jsonable(
                resolved_reporting_service.get_electricity_price_current()
            )
        }

    @app.get("/transformation-audit", response_model=TRANSFORMATION_AUDIT_RESPONSE_MODEL)
    async def get_transformation_audit(run_id: str | None = None) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Transformation audit requires a transformation service.",
            )
        records = resolved_reporting_service.get_transformation_audit(
            input_run_id=run_id
        )
        return {"rows": to_jsonable(records)}

    # ------------------------------------------------------------------
    # Finance: new dedicated endpoints
    # ------------------------------------------------------------------

    @app.get(
        "/reports/spend-by-category-monthly",
        response_model=SPEND_BY_CATEGORY_RESPONSE_MODEL,
    )
    async def get_spend_by_category_monthly(
        from_month: str | None = None,
        to_month: str | None = None,
        counterparty: str | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_spend_by_category_monthly(
            from_month=from_month,
            to_month=to_month,
            counterparty_name=counterparty,
            category=category,
        )
        return {"rows": to_jsonable(rows)}

    @app.get(
        "/reports/recent-large-transactions",
        response_model=RECENT_LARGE_TRANSACTIONS_RESPONSE_MODEL,
    )
    async def get_recent_large_transactions() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_recent_large_transactions())}

    @app.get(
        "/reports/account-balance-trend",
        response_model=ACCOUNT_BALANCE_TREND_RESPONSE_MODEL,
    )
    async def get_account_balance_trend(
        account_id: str | None = None,
        from_month: str | None = None,
        to_month: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_account_balance_trend(
            account_id=account_id,
            from_month=from_month,
            to_month=to_month,
        )
        return {"rows": to_jsonable(rows)}

    @app.get(
        "/reports/transaction-anomalies",
        response_model=TRANSACTION_ANOMALIES_RESPONSE_MODEL,
    )
    async def get_transaction_anomalies() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_transaction_anomalies_current())}

    @app.get(
        "/reports/upcoming-fixed-costs",
        response_model=UPCOMING_FIXED_COSTS_RESPONSE_MODEL,
    )
    async def get_upcoming_fixed_costs() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_upcoming_fixed_costs_30d())}

    # ------------------------------------------------------------------
    # Utilities: new dedicated endpoints
    # ------------------------------------------------------------------

    @app.get(
        "/reports/battery-plan-outcome",
        response_model=BATTERY_PLAN_OUTCOME_RESPONSE_MODEL,
    )
    async def get_battery_plan_outcome(
        decision_month: str | None = None,
    ) -> dict[str, Any]:
        """Review-only outcome for the named battery-plan decision.

        ``rows`` are verdict rows (one per decision month); ``values`` are the
        per-value disclosures. Freshness is that of the assessment;
        ``source_checks`` names months whose result was kept, or is not
        published yet, because the source could not be read lately;
        ``assessments_stopped`` says that no month is assessed any more, because
        the profile cannot be used. Estimates are never realized savings and the
        response authorizes no action.
        """
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_battery_plan_outcome(
            decision_month=decision_month,
        )
        values = resolved_reporting_service.get_battery_plan_outcome_values(
            decision_month=decision_month,
        )
        return {
            "rows": to_jsonable(rows),
            "values": to_jsonable(values),
            "decision_month": decision_month,
            "decision": BATTERY_PLAN_DECISION.to_dict(),
            "publication_keys": [
                BATTERY_PLAN_DECISION.subject_publication_key,
                *BATTERY_PLAN_DECISION.supporting_publication_keys,
            ],
            "source_checks": list_source_checks(
                control_plane_store,
                assessment_key=BATTERY_PLAN_DECISION.decision_key,
                month=decision_month,
            ),
            "assessments_stopped": assessments_stopped(
                control_plane_store,
                assessment_key=BATTERY_PLAN_DECISION.decision_key,
                has_results=bool(rows),
            ),
        }

    @app.get(
        "/reports/utility-cost-trend",
        response_model=UTILITY_COST_TREND_RESPONSE_MODEL,
    )
    async def get_utility_cost_trend(
        utility_type: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_utility_cost_trend_monthly(
            utility_type=utility_type,
        )
        return {"rows": to_jsonable(rows)}

    @app.get("/reports/usage-vs-price", response_model=USAGE_VS_PRICE_RESPONSE_MODEL)
    async def get_usage_vs_price(
        utility_type: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_usage_vs_price_summary(
            utility_type=utility_type,
        )
        return {"rows": to_jsonable(rows)}

    @app.get(
        "/reports/contract-review-candidates",
        response_model=CONTRACT_REVIEW_CANDIDATES_RESPONSE_MODEL,
    )
    async def get_contract_review_candidates() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_contract_review_candidates())}

    @app.get(
        "/reports/contract-renewal-watchlist",
        response_model=CONTRACT_RENEWAL_WATCHLIST_RESPONSE_MODEL,
    )
    async def get_contract_renewal_watchlist() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_contract_renewal_watchlist())}

    # ------------------------------------------------------------------
    # Budget: dedicated endpoints
    # ------------------------------------------------------------------

    @app.get("/reports/budget-variance", response_model=BUDGET_VARIANCE_RESPONSE_MODEL)
    async def get_budget_variance(
        budget_name: str | None = None,
        category_id: str | None = None,
        period_label: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_budget_variance(
            budget_name=budget_name,
            category_id=category_id,
            period_label=period_label,
        )
        return {"rows": to_jsonable(rows)}

    @app.get("/reports/budget-envelopes", response_model=BUDGET_ENVELOPE_DRIFT_RESPONSE_MODEL)
    async def get_budget_envelopes(
        budget_name: str | None = None,
        category_id: str | None = None,
        period_label: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_budget_envelope_drift(
            budget_name=budget_name,
            category_id=category_id,
            period_label=period_label,
        )
        return {"rows": to_jsonable(rows)}

    @app.get("/reports/budget-progress", response_model=BUDGET_PROGRESS_RESPONSE_MODEL)
    async def get_budget_progress() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_budget_progress_current())}

    # ------------------------------------------------------------------
    # Loans: dedicated endpoints
    # ------------------------------------------------------------------

    @app.get("/reports/loan-overview", response_model=LOAN_OVERVIEW_RESPONSE_MODEL)
    async def get_loan_overview() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_loan_overview())}

    @app.get("/reports/loan-schedule/{loan_id}", response_model=LOAN_SCHEDULE_RESPONSE_MODEL)
    async def get_loan_schedule(loan_id: str) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_loan_schedule_projected(loan_id=loan_id)
        return {"loan_id": loan_id, "rows": to_jsonable(rows)}

    @app.get("/reports/loan-variance", response_model=LOAN_VARIANCE_RESPONSE_MODEL)
    async def get_loan_variance(loan_id: str | None = None) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_loan_repayment_variance(loan_id=loan_id)
        return {"rows": to_jsonable(rows)}

    # ------------------------------------------------------------------
    # Household cost model: dedicated endpoints
    # ------------------------------------------------------------------

    @app.get(
        "/reports/household-cost-model",
        response_model=HOUSEHOLD_COST_MODEL_RESPONSE_MODEL,
    )
    async def get_household_cost_model(
        period_label: str | None = None,
        cost_type: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        rows = resolved_reporting_service.get_household_cost_model(
            period_label=period_label,
            cost_type=cost_type,
        )
        return {"rows": to_jsonable(rows)}

    @app.get("/reports/cost-trend", response_model=COST_TREND_RESPONSE_MODEL)
    async def get_cost_trend() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_cost_trend_12m())}

    # ------------------------------------------------------------------
    # Overview: new dedicated endpoints
    # ------------------------------------------------------------------

    @app.get("/reports/household-overview", response_model=HOUSEHOLD_OVERVIEW_RESPONSE_MODEL)
    async def get_household_overview(as_of: str | None = AS_OF_QUERY) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return _rows_as_of(
            "mart_household_overview",
            as_of,
            resolved_reporting_service.get_household_overview,
        )

    @app.get("/reports/cashflow-map", response_model=CashflowMapResponse)
    async def get_cashflow_map(
        month: str | None = None,
        include_transfers: bool = False,
        currency: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Cashflow map reporting requires a transformation service.",
            )
        if month is not None and (
            len(month) != 7 or month[4] != "-" or not month.replace("-", "").isdigit()
        ):
            raise HTTPException(status_code=400, detail="month must be YYYY-MM")
        all_monthly_rows = resolved_reporting_service.get_monthly_cashflow()
        currencies = sorted(
            {str(row["currency"]) for row in all_monthly_rows if row.get("currency")}
        )
        if currency is None and len(currencies) == 1:
            currency = currencies[0]
        if currency is None and len(currencies) > 1:
            # One flow map cannot span denominations and nothing is converted:
            # say so instead of choosing a currency or blending the totals.
            payload = build_cashflow_map(
                monthly_rows=[],
                counterparty_rows=[],
                category_rows=[],
                month=month,
                currency=None,
                include_transfers=include_transfers,
            )
            payload["months_available"] = sorted(
                {str(row["booking_month"]) for row in all_monthly_rows}
            )
            payload["disclosures"] = [
                {
                    "code": "multiple_currencies",
                    "severity": "info",
                    "message": (
                        "Transactions are held in several currencies ("
                        + ", ".join(currencies)
                        + "); they are not combined or converted. "
                        "Request one with ?currency=<code>."
                    ),
                }
            ]
            return cast(dict[str, Any], to_jsonable(payload))

        def _of_currency(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            if currency is None:
                return rows
            return [row for row in rows if str(row.get("currency")) == currency]

        monthly_rows = _of_currency(all_monthly_rows)
        months = sorted(str(row["booking_month"]) for row in monthly_rows)
        anchor_month = month if month in months else (months[-1] if months else None)
        counterparty_rows: list[dict[str, Any]] = []
        category_rows: list[dict[str, Any]] = []
        transfer_rows: list[dict[str, Any]] = []
        if anchor_month is not None:
            from_month, to_month = cashflow_map_window(anchor_month)
            counterparty_rows = _of_currency(
                resolved_reporting_service.get_monthly_cashflow_by_counterparty(
                    from_month=to_month,
                    to_month=to_month,
                )
            )
            category_rows = _of_currency(
                resolved_reporting_service.get_spend_by_category_monthly(
                    from_month=from_month,
                    to_month=to_month,
                )
            )
            # Not published yet: then the published totals leave nothing out either.
            try:
                transfer_rows = _of_currency(
                    resolved_reporting_service.get_own_account_transfers(month=to_month)
                )
            except KeyError:
                transfer_rows = []
        payload = build_cashflow_map(
            monthly_rows=monthly_rows,
            counterparty_rows=counterparty_rows,
            category_rows=category_rows,
            transfer_rows=transfer_rows,
            month=month,
            currency=currency,
            include_transfers=include_transfers,
        )
        return cast(dict[str, Any], to_jsonable(payload))

    @app.get("/reports/spend-heatmap", response_model=SpendHeatmapResponse)
    async def get_spend_heatmap(
        window: int = DEFAULT_WINDOW_DAYS,
        as_of: date | None = None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Spend heatmap reporting requires a transformation service.",
            )
        if window < 1 or window > MAX_WINDOW_DAYS:
            raise HTTPException(
                status_code=400,
                detail=f"window must be between 1 and {MAX_WINDOW_DAYS} days",
            )
        # In PUBLISHED mode a relation that was never published raises
        # KeyError; that is "not available yet", not a server fault.
        try:
            if as_of is not None:
                from_date, to_date = spend_heatmap_mart_range(as_of, window)
                rows = resolved_reporting_service.get_spend_by_weekday_hour(
                    from_date=from_date,
                    to_date=to_date,
                )
            else:
                rows = resolved_reporting_service.get_spend_by_weekday_hour()
        except KeyError as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Spend heatmap publication mart_spend_by_weekday_hour is not "
                    "published yet; run an account-transactions promotion."
                ),
            ) from exc
        # A heatmap carries one unit and nothing is converted: rows are kept
        # per currency. With several currencies and none requested the grid is
        # empty and ``currencies`` lists what can be requested.
        currencies = sorted({str(row["currency"]) for row in rows if row.get("currency")})
        if currency is None and len(currencies) == 1:
            currency = currencies[0]
        if currency is None and len(currencies) > 1:
            payload = build_spend_heatmap(
                [],
                window_days=window,
                end=as_of,
                currency=None,
                timezone=household_timezone,
            )
            payload["currencies"] = currencies
            return cast(dict[str, Any], to_jsonable(payload))
        payload = build_spend_heatmap(
            [row for row in rows if currency is None or str(row.get("currency")) == currency],
            window_days=window,
            end=as_of,
            currency=currency,
            timezone=household_timezone,
        )
        payload["currencies"] = currencies
        return cast(dict[str, Any], to_jsonable(payload))

    @app.get("/reports/homelab-roi", response_model=HOMELAB_ROI_RESPONSE_MODEL)
    async def get_homelab_roi() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_homelab_roi())}

    @app.get("/reports/attention-items", response_model=ATTENTION_ITEMS_RESPONSE_MODEL)
    async def get_attention_items(as_of: str | None = AS_OF_QUERY) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return _rows_as_of(
            "mart_open_attention_items",
            as_of,
            resolved_reporting_service.get_open_attention_items,
            snapshot_order=order_attention_items,
        )

    @app.get("/reports/recent-changes", response_model=RECENT_CHANGES_RESPONSE_MODEL)
    async def get_recent_changes(as_of: str | None = AS_OF_QUERY) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return _rows_as_of(
            "mart_recent_significant_changes",
            as_of,
            resolved_reporting_service.get_recent_significant_changes,
        )

    @app.get(
        "/reports/operating-baseline",
        response_model=OPERATING_BASELINE_RESPONSE_MODEL,
    )
    async def get_operating_baseline() -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return {"rows": to_jsonable(resolved_reporting_service.get_current_operating_baseline())}

    @app.get(
        "/reports/affordability-ratios",
        response_model=AFFORDABILITY_RATIOS_RESPONSE_MODEL,
    )
    async def get_affordability_ratios(as_of: str | None = AS_OF_QUERY) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return _rows_as_of(
            "mart_affordability_ratios",
            as_of,
            resolved_reporting_service.get_affordability_ratios,
        )

    @app.get(
        "/reports/recurring-cost-baseline",
        response_model=RECURRING_COST_BASELINE_RESPONSE_MODEL,
    )
    async def get_recurring_cost_baseline(as_of: str | None = AS_OF_QUERY) -> dict[str, Any]:
        if resolved_reporting_service is None:
            raise HTTPException(status_code=404, detail="Requires a transformation service.")
        return _rows_as_of(
            "mart_recurring_cost_baseline",
            as_of,
            resolved_reporting_service.get_recurring_cost_baseline,
        )

    # ------------------------------------------------------------------
    # Category rules and overrides
    # ------------------------------------------------------------------

    def _cat_svc() -> TransformationService:
        if transformation_service is not None:
            return transformation_service
        raise HTTPException(status_code=404, detail="Requires a transformation service.")

    @app.get("/categories/rules", response_model=CATEGORY_RULES_RESPONSE_MODEL)
    async def get_category_rules() -> dict[str, Any]:
        return {"rows": to_jsonable(category_management.list_rules(_cat_svc()))}

    @app.post("/categories/rules", status_code=201, response_model=CATEGORY_RULE_CREATE_RESPONSE_MODEL)
    async def create_category_rule(
        rule_id: str,
        pattern: str,
        category: str,
        priority: int = 0,
    ) -> dict[str, Any]:
        category_management.add_rule(
            _cat_svc(), rule_id=rule_id, pattern=pattern, category=category, priority=priority,
        )
        category_management.apply_to_reports(_cat_svc(), resolved_reporting_service)
        return {"rule_id": rule_id, "pattern": pattern, "category": category, "priority": priority}

    @app.delete("/categories/rules/{rule_id}", response_model=CATEGORY_DELETE_RESPONSE_MODEL)
    async def delete_category_rule(rule_id: str) -> dict[str, str]:
        category_management.remove_rule(_cat_svc(), rule_id=rule_id)
        category_management.apply_to_reports(_cat_svc(), resolved_reporting_service)
        return {"status": "deleted", "rule_id": rule_id}

    @app.get("/categories/overrides", response_model=CATEGORY_OVERRIDES_RESPONSE_MODEL)
    async def get_category_overrides() -> dict[str, Any]:
        return {"rows": to_jsonable(category_management.list_overrides(_cat_svc()))}

    @app.put(
        "/categories/overrides/{counterparty_name}",
        response_model=CATEGORY_OVERRIDE_CREATE_RESPONSE_MODEL,
    )
    async def set_category_override_endpoint(
        counterparty_name: str,
        category: str,
    ) -> dict[str, str]:
        category_management.set_override(
            _cat_svc(), counterparty_name=counterparty_name, category=category,
        )
        category_management.apply_to_reports(_cat_svc(), resolved_reporting_service)
        return {"counterparty_name": counterparty_name, "category": category}

    @app.delete(
        "/categories/overrides/{counterparty_name}",
        response_model=CATEGORY_OVERRIDE_DELETE_RESPONSE_MODEL,
    )
    async def delete_category_override(counterparty_name: str) -> dict[str, str]:
        category_management.remove_override(_cat_svc(), counterparty_name=counterparty_name)
        category_management.apply_to_reports(_cat_svc(), resolved_reporting_service)
        return {"status": "deleted", "counterparty_name": counterparty_name}

    # ------------------------------------------------------------------
    # Extension-based reporting (catch-all, must be last)
    # ------------------------------------------------------------------

    @app.get("/reports/{extension_key}", response_model=EXTENSION_REPORT_RESPONSE_MODEL)
    async def run_reporting_extension(
        extension_key: str,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        if not run_id:
            raise HTTPException(status_code=400, detail="run_id is required")
        extension = registry.get_extension("reporting", extension_key)
        if extension.data_access == "published" and resolved_reporting_service is None:
            raise HTTPException(
                status_code=404,
                detail="Reporting extension requires a reporting service.",
            )
        if extension.data_access == "warehouse" and transformation_service is None:
            raise HTTPException(
                status_code=404,
                detail="Reporting extension requires a transformation service.",
            )
        result = registry.execute(
            "reporting",
            extension_key,
            service=service,
            reporting_service=resolved_reporting_service,
            transformation_service=transformation_service,
            run_id=run_id,
        )
        return {"result": to_jsonable(result)}
