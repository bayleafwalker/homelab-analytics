from __future__ import annotations

import logging
from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, cast

from packages.domains.finance.pipelines.budget_models import MART_BUDGET_PROGRESS_CURRENT_TABLE
from packages.domains.homelab.pipelines.ha_action_proposals import ApprovalActionRegistry
from packages.domains.homelab.pipelines.ha_models import DIM_HA_ENTITY_TABLE
from packages.domains.homelab.pipelines.ha_policy import (
    STOPPED_PUBLICATIONS_KEY,
    HaPolicyEvaluator,
    ensure_builtin_policies,
)
from packages.pipelines.mart_read_registry import read_warehouse_mart
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.stopped_commitments import read_stopped_commitments
from packages.pipelines.transformation_service import TransformationService
from packages.platform.action_proposals import build_action_proposal_registry
from packages.platform.capability_types import CapabilityPack
from packages.platform.publication_keys import PublicationKeyResolver
from packages.shared.settings import AppSettings


@dataclass(frozen=True)
class HaStartupRuntime:
    bridge: Any | None
    policy_evaluator: HaPolicyEvaluator
    action_proposal_registry: ApprovalActionRegistry
    action_dispatcher: Any | None
    mqtt_publisher: Any | None


def _format_decimal(value: Decimal, *, precision: str = "0.01") -> str:
    quantized = value.quantize(Decimal(precision))
    normalized = format(quantized, "f").rstrip("0").rstrip(".")
    return normalized or "0"


def _decimal_from_value(value: object) -> Decimal:
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def _compute_peak_tariff_active(
    electricity_rows: list[dict],
    *,
    now: datetime | None = None,
) -> str:
    if not electricity_rows:
        return "unavailable"
    current = (now or datetime.now()).astimezone()
    if current.weekday() >= 5:
        return "off_peak"
    return "peak" if 7 <= current.hour < 22 else "off_peak"


def _compute_electricity_cost_forecast_today(
    reporting_service: ReportingService,
    *,
    now: datetime | None = None,
) -> str:
    current = (now or datetime.now()).astimezone()
    try:
        day_rows = reporting_service.get_utility_cost_summary(
            utility_type="electricity",
            granularity="day",
        )
    except Exception:
        day_rows = []

    period_rows = [
        row
        for row in day_rows
        if row.get("period_day") or row.get("period_start") or row.get("period")
    ]
    if period_rows:
        latest_period = max(
            str(
                row.get("period_day") or row.get("period_start") or row.get("period")
            )
            for row in period_rows
        )
        latest_rows = [
            row
            for row in period_rows
            if str(row.get("period_day") or row.get("period_start") or row.get("period"))
            == latest_period
        ]
        # A bare number cannot carry a denomination: it is only available when
        # every billed row of the latest period is in one currency. A
        # usage-only period (no currency) has no cost to forecast.
        currencies = {str(row["currency"]) for row in latest_rows if row.get("currency")}
        if len(currencies) != 1:
            return "unavailable"
        latest_total = Decimal("0")
        for row in latest_rows:
            if row.get("currency"):
                latest_total += _decimal_from_value(row.get("billed_amount"))
        return _format_decimal(latest_total)

    try:
        trend_rows = reporting_service.get_utility_cost_trend_monthly(
            utility_type="electricity"
        )
    except Exception:
        trend_rows = []

    billed_trend = [row for row in trend_rows if row.get("currency")]
    if not billed_trend:
        return "unavailable"

    latest_month = max(str(row.get("billing_month") or "") for row in billed_trend)
    latest_month_rows = [
        row for row in billed_trend if str(row.get("billing_month") or "") == latest_month
    ]
    # Several currencies cannot be expressed as one number, and none is chosen.
    if len({str(row["currency"]) for row in latest_month_rows}) != 1:
        return "unavailable"
    total_cost = sum(
        (_decimal_from_value(row.get("total_cost")) for row in latest_month_rows), Decimal("0")
    )
    days_in_month = monthrange(current.year, current.month)[1]
    if days_in_month <= 0:
        return "unavailable"
    forecast = total_cost / Decimal(days_in_month)
    return _format_decimal(cast(Decimal, forecast))


def _compute_maintenance_state(reporting_service: ReportingService) -> tuple[str, str]:
    try:
        service_rows = reporting_service.get_service_health_current()
    except Exception:
        service_rows = []
    try:
        storage_rows = reporting_service.get_storage_risk()
    except Exception:
        storage_rows = []

    issue_count = sum(
        1
        for row in service_rows
        if str(row.get("state") or "").lower() in {"degraded", "stopped"}
    ) + sum(
        1
        for row in storage_rows
        if str(row.get("risk_tier") or "").lower() in {"warn", "crit"}
    )
    return ("on" if issue_count > 0 else "off"), str(issue_count)


def _compute_contract_renewal_due_count(reporting_service: ReportingService) -> str:
    try:
        return str(len(reporting_service.get_contract_renewal_watchlist()))
    except Exception:
        return "unavailable"


def _build_bridge_status_state(ha_bridge: Any | None) -> dict[str, Any]:
    if ha_bridge is None:
        return {
            "bridge_connected": False,
            "bridge_last_sync_at": None,
            "bridge_reconnect_count": 0,
        }
    bridge_status = ha_bridge.get_status()
    return {
        "bridge_connected": bridge_status.get("connected", False),
        "bridge_last_sync_at": bridge_status.get("last_sync_at"),
        "bridge_reconnect_count": bridge_status.get("reconnect_count", 0),
    }


def _build_approval_status_state(
    ha_action_dispatcher: Any | None,
) -> dict[str, int]:
    if ha_action_dispatcher is None:
        return {
            "approval_tracked_count": 0,
            "approval_pending_count": 0,
        }
    approval_status = ha_action_dispatcher.get_status()
    return {
        "approval_tracked_count": approval_status.get("approval_tracked_count", 0),
        "approval_pending_count": approval_status.get("approval_pending_count", 0),
    }


# Rows read per referenced publication in one policy evaluation cycle.
# Value-comparison rules consume the first row; a small bound keeps the read
# cheap while leaving room for future multi-row rule kinds.
_POLICY_PUBLICATION_ROW_LIMIT = 25


def build_ha_startup_runtime(
    settings: AppSettings,
    *,
    transformation_service: TransformationService,
    reporting_service: ReportingService,
    capability_packs: Sequence[CapabilityPack],
    control_plane_store: Any | None = None,
    extension_registry: Any | None = None,
) -> HaStartupRuntime:
    from packages.domains.homelab.pipelines.ha_action_dispatcher import HaActionDispatcher
    from packages.domains.homelab.pipelines.ha_bridge import HaBridgeWorker
    from packages.domains.homelab.pipelines.ha_contract_renderer import HaContractRenderer
    from packages.domains.homelab.pipelines.ha_mqtt_publisher import HaMqttPublisher

    ha_bridge = None
    if settings.ha_url and settings.ha_token:
        ha_bridge = HaBridgeWorker(
            transformation_service.ingest_ha_states,
            ha_url=settings.ha_url,
            ha_token=settings.ha_token,
        )

    def _policy_fetch_fn() -> dict:
        try:
            budget_rows = read_warehouse_mart(
                transformation_service, MART_BUDGET_PROGRESS_CURRENT_TABLE
            )
        except Exception:
            budget_rows = []
        try:
            ha_entities = read_warehouse_mart(transformation_service, DIM_HA_ENTITY_TABLE)
        except Exception:
            ha_entities = []
        return {
            **_build_bridge_status_state(ha_bridge),
            "budget_rows": budget_rows,
            "ha_entities": ha_entities,
        }

    from packages.pipelines.composition.publication_contract_inputs import (
        build_policy_referenceable_contracts,
    )

    # Same source as the create-time allowlist: a key an operator may
    # reference is exactly a key evaluation can resolve to a relation.
    relation_by_publication_key = {
        contract.publication_key: contract.relation_name
        for contract in build_policy_referenceable_contracts(
            capability_packs,
            extension_registry=extension_registry,
        )
    }

    def _publication_fetch_fn(keys: frozenset[str]) -> dict:
        """Batched, deduplicated publication read for one evaluation cycle.

        Reads go through the reporting layer only. A key that cannot be
        resolved or read is omitted, so its policies evaluate ``unavailable``
        rather than against mixed-moment or guessed data.
        """
        fetched: dict = {}
        stopped: set[str] = set()
        commitments = read_stopped_commitments(control_plane_store)
        for key in sorted(keys):
            relation_name = relation_by_publication_key.get(key)
            if relation_name is None:
                continue
            try:
                sampled = reporting_service.sample_publication_rows(
                    relation_name,
                    limit=_POLICY_PUBLICATION_ROW_LIMIT,
                )
            except Exception:
                sampled = None
            if sampled is None:
                continue
            rows, _total = sampled
            fetched[f"publication_{key}"] = rows
            # A rule compares the first row.
            if rows and commitments.covers_row(relation_name, rows[0]):
                stopped.add(key)
        fetched[STOPPED_PUBLICATIONS_KEY] = stopped
        return fetched

    # The control-plane store doubles as the policy registry store (the
    # registry mixin is part of the control-plane repository). The snapshot
    # file lives under data_dir, outside the registry's failure domain, so a
    # registry outage degrades to last-known-good instead of reviving code
    # defaults.
    ha_policy_evaluator = HaPolicyEvaluator(
        _policy_fetch_fn,
        control_plane_store=control_plane_store,
        policy_registry_store=control_plane_store,
        snapshot_path=settings.data_dir / "ha-policy-effective-snapshot.json",
        publication_fetch_fn=_publication_fetch_fn,
        publication_key_resolver=PublicationKeyResolver.from_capability_packs(capability_packs),
    )
    if control_plane_store is not None:
        seed_summary = ensure_builtin_policies(
            control_plane_store,
            seed_state_path=settings.data_dir / "ha-policy-seed-state.json",
        )
        logging.getLogger("homelab_analytics.ha_startup").info(
            "policy seed reconciliation", extra={"summary": seed_summary}
        )
    # The control-plane store persists the approval queue across restarts.
    ha_action_proposal_registry = build_action_proposal_registry(control_plane_store)

    ha_action_dispatcher = None
    if settings.ha_url and settings.ha_token and settings.ha_actions_enabled:
        ha_action_dispatcher = HaActionDispatcher(
            ha_url=settings.ha_url,
            ha_token=settings.ha_token,
            evaluator=ha_policy_evaluator,
            proposal_registry=ha_action_proposal_registry,
        )

    ha_mqtt_publisher = None
    if settings.ha_mqtt_broker_url:
        ha_contract_renderer = HaContractRenderer(
            reporting_service,
            capability_packs=capability_packs,
        )

        def _mqtt_fetch_fn() -> dict:
            platform_state: dict = {
                **_build_bridge_status_state(ha_bridge),
                **_build_approval_status_state(ha_action_dispatcher),
            }
            try:
                electricity_rows = reporting_service.get_electricity_price_current()
            except Exception:
                electricity_rows = []
            platform_state["peak_tariff_active"] = _compute_peak_tariff_active(
                electricity_rows
            )

            platform_state["electricity_cost_forecast_today"] = (
                _compute_electricity_cost_forecast_today(reporting_service)
            )
            maintenance_due, maintenance_issue_count = _compute_maintenance_state(
                reporting_service
            )
            platform_state["maintenance_due"] = maintenance_due
            platform_state["maintenance_issue_count"] = maintenance_issue_count
            platform_state["contract_renewal_due_count"] = (
                _compute_contract_renewal_due_count(reporting_service)
            )
            for result in ha_policy_evaluator.evaluate():
                platform_state[f"policy_{result.id}"] = result.verdict
            platform_state.update(ha_contract_renderer.render_states())
            return platform_state

        ha_mqtt_publisher = HaMqttPublisher(
            _mqtt_fetch_fn,
            broker_url=settings.ha_mqtt_broker_url,
            username=settings.ha_mqtt_username,
            password=settings.ha_mqtt_password,
            action_dispatcher=ha_action_dispatcher,
            entities=ha_contract_renderer.entity_definitions(),
        )

    return HaStartupRuntime(
        bridge=ha_bridge,
        policy_evaluator=ha_policy_evaluator,
        action_proposal_registry=ha_action_proposal_registry,
        action_dispatcher=ha_action_dispatcher,
        mqtt_publisher=ha_mqtt_publisher,
    )
