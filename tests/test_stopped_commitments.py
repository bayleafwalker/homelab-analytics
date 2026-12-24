"""HLA-K01: a stopped commitment makes no new proactive proposal on any surface."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from apps.api.app import create_app
from apps.api.ha_startup import build_ha_startup_runtime
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.overview.pipelines.transformation_overview import (
    refresh_open_attention_items,
)
from packages.domains.utilities.battery_plan_decision import BATTERY_PLAN_DECISION
from packages.domains.utilities.energy_contract_decision import ENERGY_CONTRACT_DECISION
from packages.domains.utilities.pipelines.transformation_utilities import (
    refresh_contract_renewal_watchlist,
    refresh_contract_review_candidates,
)
from packages.pipelines.composition.builtin_packs import BUILTIN_CAPABILITY_PACKS
from packages.pipelines.stopped_commitments import StoppedCommitments, without_stopped_reviews
from packages.storage.control_plane import (
    PolicyDefinitionCreate,
    PublicationConfidenceSnapshotCreate,
)
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_battery_plan_assessment import NOW, Household, _month

BATTERY, CONTRACT = BATTERY_PLAN_DECISION.decision_key, ENERGY_CONTRACT_DECISION.decision_key
CURRENT_REVIEW = "review_current_above_market_average"
QUOTE_REVIEW = "review_quote_long_tenure_no_expiry"
RENEWAL_PREFIX = "renewal_current_"
CURRENT_NAME = "Review contract: current-provider"
RULE = {
    "rule_kind": "publication_value_comparison",
    "publication_key": "battery_plan_outcome",
    "field_name": "estimated_net_benefit_eur",
    "operator": "lt",
    "threshold": 0,
}


def _price(contract_id: str, price: str, valid_to: str | None) -> dict[str, Any]:
    return {
        "contract_id": contract_id, "contract_name": contract_id,
        "provider": f"{contract_id}-provider", "contract_type": "electricity",
        "price_component": "energy", "billing_cycle": "per_kwh", "unit_price": price,
        "currency": "EUR", "quantity_unit": "kWh", "valid_from": "2025-01-01",
        "valid_to": valid_to, "status": "active",
    }


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    household = Household(tmp_path)
    household.snapshot({"2026-03": _month("30.00", "2026-03")})
    household.refresh()
    transformation, reporting = household.services(NOW)
    store = transformation.store

    def insert(table: str, rows: list[dict[str, Any]]) -> None:
        columns = {row[0] for row in store.fetchall(f"DESCRIBE {table}")}
        store.insert_rows(table, [{k: v for k, v in r.items() if k in columns} for r in rows])

    renews = (datetime.now(UTC).date() + timedelta(days=5)).isoformat()
    prices = [_price("current", "0.12", renews), _price("quote", "0.06", None)]
    insert("mart_contract_price_current", prices)
    insert("mart_electricity_price_current", prices)
    insert(
        "mart_utility_cost_trend_monthly",
        [
            {
                "billing_month": f"2025-{month:02d}", "utility_type": "electricity",
                "total_cost": 60, "usage_amount": 400, "currency": "EUR", "meter_count": 1,
                "unit_price_effective": 0.15,
            }
            for month in range(1, 13)
        ],
    )
    refresh_contract_review_candidates(store)
    refresh_contract_renewal_watchlist(store)
    refresh_open_attention_items(store)
    control_plane = household.control_plane
    control_plane.record_publication_confidence_snapshot(
        tuple(
            PublicationConfidenceSnapshotCreate(
                snapshot_id=f"trusted-{key}", publication_key=key,
                assessed_at=datetime.now(UTC) + timedelta(seconds=1), freshness_state="current",
                completeness_pct=100, confidence_verdict="trustworthy",
                quality_flags={"validation_errors": 0, "rejected_runs": 0},
                contributing_run_ids=("run-1",), source_freshness_states={},
            )
            for key in ("mart_open_attention_items", "mart_battery_plan_outcome")
        )
    )
    control_plane.create_policy_definition(
        PolicyDefinitionCreate(
            policy_id="battery_watch", display_name="Battery watch",
            policy_kind="declarative_rule", rule_schema_version="1.0",
            rule_document=json.dumps(RULE), enabled=True, source_kind="operator",
            description="", creator="operator",
        )
    )
    evaluator = build_ha_startup_runtime(
        household.settings,
        transformation_service=transformation,
        reporting_service=reporting,
        capability_packs=BUILTIN_CAPABILITY_PACKS,
        control_plane_store=control_plane,
    ).policy_evaluator
    return TestClient(
        create_app(
            AccountTransactionService(
                landing_root=household.settings.landing_root,
                metadata_repository=RunMetadataRepository(household.settings.metadata_database_path),
            ),
            config_repository=control_plane,
            transformation_service=transformation,
            reporting_service=reporting,
            ha_policy_evaluator=evaluator,
            enable_unsafe_admin=True,
        )
    )


def _decide_and_stop(client: TestClient, key: str, period: str, outcome: str) -> str:
    created = client.post(
        "/control/decisions",
        json={
            "decision_key": key, "subject_period": period, "outcome": outcome,
            "rationale": "Settled.",
        },
    )
    assert created.status_code == 201, created.text
    decision_id = created.json()["decision"]["decision_id"]
    stopped = client.post(
        f"/control/decisions/{decision_id}/stop",
        json={"stop_condition_key": "purpose_expired", "reason": "Done."},
    )
    assert stopped.status_code == 201, stopped.text
    return str(decision_id)


def _surfaces(client: TestClient) -> dict[str, Any]:
    sections = {item["key"]: item for item in client.get("/api/briefing").json()["sections"]}
    answer = client.get(
        "/api/assistant/answer",
        params={"question": "what needs attention", "domain": "operations"},
    ).json()
    cards = client.get("/reports/domain-cards").json()["cards"]
    preview = client.post("/control/policies/preview", json={"rule_document": RULE})
    assert preview.status_code == 200, preview.text
    return {
        "attention": {
            RENEWAL_PREFIX if row["item_id"].startswith(RENEWAL_PREFIX) else row["item_id"]
            for row in client.get("/reports/attention-items").json()["rows"]
        },
        "brief_attention": json.dumps(sections["attention"]),
        "brief_battery": json.dumps(sections["battery"]),
        "brief_policies": {i["item_id"]: i for i in sections["policies"]["items"]},
        "assistant": json.dumps(answer),
        "cards": json.dumps(cards),
        "preview": preview.json()["preview"],
    }


def test_no_surface_proposes_what_the_household_stopped(client: TestClient) -> None:
    before = _surfaces(client)
    assert before["attention"] == {CURRENT_REVIEW, QUOTE_REVIEW, RENEWAL_PREFIX}
    assert "a review may be due" in before["brief_battery"]
    assert before["preview"]["verdict"] == "breach"
    assert before["brief_policies"]["policies:battery_watch"]["severity"] == "critical"
    for name in ("brief_attention", "assistant"):
        assert CURRENT_NAME in before[name]

    battery = _decide_and_stop(client, BATTERY, "2026-03", "keep_current_plan")
    contract = _decide_and_stop(client, CONTRACT, "current", "keep_current_contract")

    after = _surfaces(client)
    # The renewal is a dated fact, and nobody stopped the other contract.
    assert after["attention"] == {QUOTE_REVIEW, RENEWAL_PREFIX}
    for name in ("brief_attention", "assistant", "cards"):
        assert CURRENT_NAME not in after[name]
        assert "Upcoming renewal" in after[name]
    assert "review may be due" not in after["brief_battery"]
    assert "no review is proposed" in after["brief_battery"]
    assert after["preview"]["verdict"] == "unavailable"
    assert after["preview"]["metadata"]["commitment_stopped"] is True
    assert "policies:battery_watch" not in after["brief_policies"]
    assert after["brief_policies"]["policies:stopped"]["severity"] == "info"

    # Reports and the ledger keep everything.
    assert client.get("/reports/contract-review-candidates").json()["rows"]
    [row] = client.get("/reports/battery-plan-outcome").json()["rows"]
    assert row["verdict"] == "no_benefit_estimated"
    for decision_id in (battery, contract):
        decision = client.get(f"/control/decisions/{decision_id}").json()["decision"]
        assert decision["rationale"] == "Settled." and decision["evidence_snapshot"]
        assert [event["event_kind"] for event in decision["history"]] == ["stopped"]

    for decision_id in (battery, contract):
        client.post(f"/control/decisions/{decision_id}/reopen", json={"reason": "Again."})
    resumed = _surfaces(client)
    assert resumed["attention"] == before["attention"]
    assert "a review may be due" in resumed["brief_battery"]
    assert resumed["preview"]["verdict"] == "breach"
    assert "policies:battery_watch" in resumed["brief_policies"]


def test_a_stopped_contract_does_not_silence_a_rule_over_a_live_one(
    client: TestClient,
) -> None:
    rule = {
        **RULE,
        "publication_key": "contract_review_candidates",
        "field_name": "score",
        "operator": "gte",
        "threshold": 1,
    }

    def preview() -> dict[str, Any]:
        response = client.post("/control/policies/preview", json={"rule_document": rule})
        assert response.status_code == 200, response.text
        return response.json()["preview"]

    rows = client.get("/reports/contract-review-candidates").json()["rows"]
    first = rows[0]["contract_id"]
    others = [row["contract_id"] for row in rows[1:]]
    assert others
    assert preview()["verdict"] == "breach"

    _decide_and_stop(client, CONTRACT, first, "keep_current_contract")
    assert preview()["verdict"] == "breach"

    for contract_id in others:
        _decide_and_stop(client, CONTRACT, contract_id, "keep_current_contract")
    assert preview()["verdict"] == "unavailable"


def test_a_stop_covers_its_own_subject_only() -> None:
    jan, feb, mar = (f"2026-0{month}" for month in (1, 2, 3))
    commitments = StoppedCommitments(
        stopped=frozenset({(BATTERY, jan), (CONTRACT, "old")}), live=frozenset()
    )
    # The next month asks the same question; another contract does not.
    assert commitments.covers(BATTERY_PLAN_DECISION, feb)
    assert commitments.covers(ENERGY_CONTRACT_DECISION, "old")
    assert not commitments.covers(ENERGY_CONTRACT_DECISION, "new")

    resumed = StoppedCommitments(
        stopped=frozenset({(BATTERY, jan)}), live=frozenset({(BATTERY, feb)})
    )
    assert resumed.covers(BATTERY_PLAN_DECISION, jan)
    assert not resumed.covers(BATTERY_PLAN_DECISION, feb)
    assert not resumed.covers(BATTERY_PLAN_DECISION, mar)
    assert not StoppedCommitments().covers(BATTERY_PLAN_DECISION, jan)


def test_attention_item_whose_id_a_live_contract_shares_stays(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "packages.pipelines.stopped_commitments.read_stopped_commitments",
        lambda store: StoppedCommitments(stopped=frozenset({(CONTRACT, "a"), (CONTRACT, "c")})),
    )
    items = [
        {"item_type": "contract_review", "item_id": item_id}
        for item_id in ("review_a_b_x", "review_c_x")
    ]
    candidates = [
        {"contract_id": "a", "reason": "b_x"},
        {"contract_id": "a_b", "reason": "x"},
        {"contract_id": "c", "reason": "x"},
    ]
    assert without_stopped_reviews(items, None, lambda: candidates) == items[:1]
