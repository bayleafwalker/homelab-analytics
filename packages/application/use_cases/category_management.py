"""Application use-cases for category rule and override management.

Surfaces call these functions; they do not call TransformationService directly.
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from packages.pipelines.reporting_service import ReportingService
    from packages.pipelines.transformation_service import TransformationService

logger = logging.getLogger(__name__)

_SPEND_MARTS = [
    "mart_spend_by_category_monthly",
    # Also read categories.
    "mart_household_cost_model",
    "mart_cost_trend_12m",
    "mart_affordability_ratios",
    "mart_almanac_transaction",
]
#: Built from spend by category; refreshed only once there is a budget.
_BUDGET_MARTS = [
    "mart_budget_variance",
    "mart_budget_progress_current",
    "mart_budget_envelope_drift",
]


def apply_to_reports(
    svc: "TransformationService", reporting: "ReportingService | None"
) -> None:
    """Show a changed rule or override now, not after the next import.

    Removing the rule or override and applying again takes the change back.
    A failure here is logged, not raised: the change is already saved and the
    next import applies it.
    """
    if not svc.count_transactions():
        return
    marts = list(_SPEND_MARTS)
    if svc.get_current_dimension_rows("dim_budget"):
        marts += _BUDGET_MARTS
    try:
        svc.refresh_publications(marts)
        if reporting is not None:
            reporting.publish_publications(marts)
    except Exception:
        logger.warning("saved category change not yet in reports", exc_info=True)
        if reporting is not None:
            reporting.calendar_behind()


def list_rules(svc: "TransformationService") -> list[dict[str, Any]]:
    return svc.list_category_rules()


def add_rule(
    svc: "TransformationService",
    *,
    rule_id: str,
    pattern: str,
    category: str,
    priority: int = 0,
) -> None:
    svc.add_category_rule(
        rule_id=rule_id,
        pattern=pattern,
        category=category,
        priority=priority,
    )


def remove_rule(svc: "TransformationService", *, rule_id: str) -> None:
    svc.remove_category_rule(rule_id=rule_id)


def list_overrides(svc: "TransformationService") -> list[dict[str, Any]]:
    return svc.list_category_overrides()


def set_override(
    svc: "TransformationService",
    *,
    counterparty_name: str,
    category: str,
) -> None:
    svc.set_category_override(counterparty_name=counterparty_name, category=category)


def remove_override(svc: "TransformationService", *, counterparty_name: str) -> None:
    svc.remove_category_override(counterparty_name=counterparty_name)
