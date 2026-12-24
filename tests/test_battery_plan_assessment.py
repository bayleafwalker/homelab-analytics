"""Published assessments in the outcome feed, and the unattended assessment step."""

from __future__ import annotations

import io
import json
import logging
import sqlite3
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from apps.api.app import create_app
from apps.worker.battery_plan_assessment import (
    BatteryPlanAssessmentRunner,
    publish_and_record_battery_plan,
)
from apps.worker.command_handlers.decision_commands import handle_export_outcome_references
from apps.worker.command_parser import build_parser
from apps.worker.main import main
from packages.application.use_cases.assessment_outcome_reference import (
    pending_assessment_revisions,
    record_assessment_outcomes,
)
from packages.application.use_cases.decision_ledger import DecisionRequest, record_decision
from packages.application.use_cases.decision_outcome_reference import (
    IDEMPOTENCY_KEY_PATTERN,
    build_outcome_references,
    outcome_reference_feed,
)
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.homelab.pipelines.ha_models import FACT_HA_STATE_CHANGE_TABLE
from packages.domains.homelab.pipelines.ha_service import ensure_ha_storage
from packages.domains.utilities.pipelines import battery_plan_outcome
from packages.domains.utilities.pipelines.battery_plan_outcome import (
    BATTERY_PLAN_PROFILE_ENV,
    BatteryPlanProfileResolution,
    get_battery_plan_outcome,
    parse_battery_plan_profile,
)
from packages.pipelines import household_decisions, reporting_service
from packages.pipelines.household_decisions import get_decision_definition, read_decision_subject
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.transformation_service import TransformationService
from packages.platform.decision_definitions import DecisionDefinition
from packages.shared.metrics import MetricsRegistry
from packages.shared.settings import AppSettings
from packages.storage.duckdb_store import DuckDBStore, WarehouseBusyError
from packages.storage.ingestion_config import IngestionConfigRepository
from packages.storage.run_metadata import RunMetadataRepository
from tests.control_plane_test_support import assert_assessment_outcome_log_behaviour
from tests.decision_lifecycle_support import (
    DECIDED_AT,
    OPERATOR,
    SubjectTable,
    battery_row,
    definition_lookup,
    forget_announced_evidence,
)
from tests.test_kotiakku_evidence import _TARIFF_SNAPSHOT, _tariff_snapshot_id

KEY = "kotiakku_battery_plan_review"
SAVINGS_ENTITY = "sensor.synthetic_total_battery_savings"
TIMEZONE = "Europe/Helsinki"
NOW = datetime(2026, 4, 10, 12, 0, tzinfo=UTC)
# Household-local months, including the March daylight-saving change.
WINDOWS = {"2025-12": 8928, "2026-01": 8928, "2026-02": 8064, "2026-03": 8916, "2026-04": 8640}


def _profile(**overrides: Any) -> BatteryPlanProfileResolution:
    document = {
        "entity_map": {"battery_savings": SAVINGS_ENTITY},
        "household_timezone": TIMEZONE,
        **overrides,
    }
    return parse_battery_plan_profile(document)


def _month(savings: str, month: str, *, skipped: int = 0) -> dict[str, Any]:
    windows = WINDOWS.get(month, 8928)
    return {
        "processed_window_count": windows,
        "savings_window_count": windows - skipped,
        "skipped_savings_window_count": skipped,
        "estimated_savings_eur": savings,
        "tariff_snapshot_id": _tariff_snapshot_id(_TARIFF_SNAPSHOT),
        "tariff_snapshot": _TARIFF_SNAPSHOT,
    }


class Household:
    """A file-backed warehouse, a control plane and the services over them."""

    def __init__(self, root: Path) -> None:
        self.settings = AppSettings(
            data_dir=root,
            landing_root=root / "landing",
            metadata_database_path=root / "metadata" / "runs.db",
            account_transactions_inbox_dir=root / "inbox",
            processed_files_dir=root / "processed",
            failed_files_dir=root / "failed",
            api_host="127.0.0.1",
            api_port=8080,
            web_host="127.0.0.1",
            web_port=8081,
            worker_poll_interval_seconds=1,
        )
        self.path = self.settings.resolved_analytics_database_path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.control_plane = IngestionConfigRepository(
            self.settings.resolved_config_database_path
        )
        self.profile = _profile()
        self.write_sessions = 0
        self.runs = 0

    def snapshot(
        self, months: dict[str, dict[str, Any]], *, at: datetime = NOW, cost: str = "49.0"
    ) -> None:
        """The source reports ``months`` five minutes before ``at``."""
        self.runs += 1
        store = DuckDBStore.open(str(self.path))
        ensure_ha_storage(store)
        attributes = {
            "evidence_contract_version": "1.0",
            "calculation_method": "battery_vs_no_battery_site_cost_v1",
            "source_period_minutes": 5,
            "last_period_end": (at - timedelta(minutes=5)).isoformat(),
            "monthly_battery_savings_eur": {
                month: item["estimated_savings_eur"] for month, item in months.items()
            },
            "monthly_battery_evidence": months,
            "battery_monthly_cost_eur": cost,
        }
        store.insert_rows(
            FACT_HA_STATE_CHANGE_TABLE,
            [
                {
                    "entity_id": SAVINGS_ENTITY,
                    "canonical_id": SAVINGS_ENTITY,
                    "state": "1",
                    "attributes": json.dumps(attributes),
                    "changed_at": at.isoformat(),
                    "ingested_at": at.isoformat(),
                    "run_id": f"run-{self.runs}",
                }
            ],
        )
        store.close()

    def unavailable(self, *, at: datetime) -> None:
        store = DuckDBStore.open(str(self.path))
        store.insert_rows(
            FACT_HA_STATE_CHANGE_TABLE,
            [
                {
                    "entity_id": SAVINGS_ENTITY,
                    "canonical_id": SAVINGS_ENTITY,
                    "state": "unavailable",
                    "attributes": None,
                    "changed_at": at.isoformat(),
                    "ingested_at": at.isoformat(),
                    "run_id": "run-unavailable",
                }
            ],
        )
        store.close()

    def services(self, now: datetime) -> tuple[TransformationService, ReportingService]:
        self.write_sessions += 1
        transformation = TransformationService(
            DuckDBStore.open(str(self.path)),
            control_plane_store=self.control_plane,
            battery_plan_profile_loader=lambda: self.profile,
            clock=lambda: now,
        )
        return transformation, ReportingService(
            transformation, control_plane_store=self.control_plane
        )

    def refresh(self, now: datetime = NOW) -> dict[str, Any]:
        """What ``refresh-battery-plan-outcome`` does."""
        transformation, reporting = self.services(now)
        try:
            return publish_and_record_battery_plan(
                transformation, reporting, self.control_plane
            )
        finally:
            transformation.store.close()

    def runner(self, **overrides: Any) -> BatteryPlanAssessmentRunner:
        settings = replace(self.settings, **overrides)
        return BatteryPlanAssessmentRunner(
            settings,
            build_services=lambda: self.services(self.now),
            control_plane=self.control_plane,
            logger=logging.getLogger("test"),
            registry=MetricsRegistry(),
            profile_loader=lambda: self.profile,
        )

    now = NOW

    def run(self, now: datetime = NOW) -> dict[str, Any]:
        self.now = now
        result = self.runner().maybe_run(now=now)
        assert result is not None
        return result

    def run_if_any(self, now: datetime) -> dict[str, Any] | None:
        """``run``, but a missing profile gives no result."""
        self.now = now
        return self.runner().maybe_run(now=now)

    def rows(self) -> dict[str, dict[str, Any]]:
        store = DuckDBStore.open(str(self.path), read_only=True)
        try:
            return {row["decision_month"]: row for row in get_battery_plan_outcome(store)}
        finally:
            store.close()

    def events(self, **kwargs: Any) -> list[dict[str, Any]]:
        return outcome_reference_feed(self.control_plane, **kwargs)["events"]


@pytest.fixture
def household(tmp_path: Path) -> Household:
    return Household(tmp_path)


def _by_key(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["key"]: item for item in items}


# --- Outcome A: assessments in the feed ------------------------------------


def test_published_assessment_is_exported_as_an_assessment_not_a_decision(
    household: Household,
) -> None:
    household.profile = _profile(decision_months=["2026-01"])
    household.snapshot({"2026-01": _month("30.0", "2026-01")})
    result = household.refresh()

    [event] = household.events()
    data = event["data"]
    assert result["assessment_events"] == [event["event_id"]] == [data["event_id"]]
    assert event["terminal"] is False
    assert data["attention"] == {
        "measured_minutes": None, "capture_coverage": "not_captured", "unknown_is_zero": False,
    }
    assert data["review_cost"] == {
        "value_eur": None, "capture_coverage": "not_captured", "unknown_is_zero": False,
    }
    assert data["schema_version"] == "hla-assessment-reference/v1"
    assert data["record_kind"] == "assessment"
    assert data["is_decision"] is False
    assert data["decision_ref"] is None and data["work_ref"] is None
    assert "commitment_ref" not in data
    assert data["outcome_ref"] == f"hla:assessment:{KEY}:2026-01"
    assert data["authority"] == {
        "owner": "homelab-analytics",
        "household_authority_transferred": False,
        "actuation_authorized": False,
    }
    assert data["observation_window"] == {"start": "2026-01-01", "end": "2026-01-31"}
    assert data["result"] == "no_benefit_estimated"
    assert data["claim_basis"] == "source_estimate"

    # Measured, estimated and cost values are separate and never zero-filled.
    measured = _by_key(data["measured"]["values"])
    assert measured["grid_to_house_kwh"] == {
        "key": "grid_to_house_kwh",
        "value": None,
        "unit": "kWh",
        "status": "derived",
        "is_missing": True,
    }
    assert data["measured"]["complete_window_count"] is None
    estimates = _by_key(data["estimates"]["values"])
    assert set(estimates) == {"estimated_savings_eur", "estimated_net_benefit_eur"}
    assert estimates["estimated_savings_eur"]["value"] == "30.0000"
    assert estimates["estimated_net_benefit_eur"]["value"] == "-19.0000"
    assert data["monthly_cost"]["effective"]["value"] == "49.0000"
    assert data["monthly_cost"]["effective"]["status"] == "user_entered"
    assert _by_key(data["monthly_cost"]["inputs"])["battery_total_cost_eur"]["value"] is None
    assert not (set(measured) | set(estimates)) & {"effective_monthly_cost_eur"}
    assert data["coverage"]["coverage_pct"] == "100.0000"
    assert data["coverage"]["expected_window_count"] == 8928
    assert data["tariff_basis"]["snapshot_id"] == _tariff_snapshot_id(_TARIFF_SNAPSHOT)
    assert data["tariff_basis"]["tariff_mode"] == "spot_only"
    assert data["gaps"]["reason_codes"] == []
    assert "net_site_cost_eur" in data["gaps"]["missing_fields"]
    assert IDEMPOTENCY_KEY_PATTERN.match(data["idempotency_key"])

    # No source rows, entity ids, run ids or credentials; no decision invented.
    text = json.dumps(data)
    for forbidden in ("sensor.", "run-1", "monthly_battery_evidence", "token", "rationale"):
        assert forbidden not in text
    assert household.control_plane.list_decision_records() == []


def test_insufficient_evidence_claims_no_saving_and_unknown_is_not_zero(
    household: Household,
) -> None:
    household.profile = _profile(decision_months=["2026-01", "2026-02"])
    # January skipped windows although the source still offers a figure;
    # February has no evidence at all.
    household.snapshot({"2026-01": _month("60.0", "2026-01", skipped=100)})
    household.refresh()

    january, february = (event["data"] for event in household.events())
    for data in (january, february):
        assert data["result"] == "insufficient_evidence"
        assert data["evidence_status"] == "insufficient"
        assert data["claim_basis"] == "none"
        assert data["estimates"]["claimed"] is False
        for item in data["estimates"]["values"]:
            assert item["value"] is None
            assert item["withheld_reason"] == "insufficient_evidence"
    assert "60.0" not in json.dumps(january)
    assert january["gaps"]["reason_codes"] == ["monthly_window_counters_incomplete"]
    assert float(january["coverage"]["coverage_pct"]) == pytest.approx(98.8799)
    # The mart stores 0 for a coverage nobody attested; the reference does not.
    assert float(household.rows()["2026-02"]["coverage_pct"]) == 0
    assert february["coverage"]["coverage_pct"] is None
    assert february["coverage"]["is_missing"] is True
    assert february["tariff_basis"]["is_missing"] is True


def test_rerun_repeats_the_event_and_a_changed_result_supersedes_it(
    household: Household,
) -> None:
    household.profile = _profile(decision_months=["2026-01", "2026-02"])
    months = {"2026-01": _month("30.0", "2026-01"), "2026-02": _month("55.0", "2026-02")}
    household.snapshot(months)
    household.refresh()
    first = household.events()

    # Another day, another source run: new assessment ids, same result.
    later = NOW + timedelta(days=1)
    before = household.rows()["2026-01"]["assessment_id"]
    household.snapshot(months, at=later)
    assert household.refresh(later)["assessment_events"] == []
    assert household.rows()["2026-01"]["assessment_id"] != before
    assert household.events() == first

    # The source corrects January; February is untouched.
    corrected_at = NOW + timedelta(days=2)
    household.snapshot({**months, "2026-01": _month("52.5", "2026-01")}, at=corrected_at)
    household.refresh(corrected_at)
    original, correction, february = household.events()
    assert [original, february] == first
    assert correction["data"]["revision"] == 2
    assert correction["data"]["supersedes"] == original["event_id"]
    assert correction["event_id"] != original["event_id"]
    assert correction["data"]["result"] == "benefit_estimated"
    assert [event["event_id"] for event in household.events(include_history=False)] == [
        correction["event_id"],
        february["event_id"],
    ]

    # Going back to the first result is a third event, not the first one again.
    reverted_at = NOW + timedelta(days=3)
    household.snapshot(months, at=reverted_at)
    household.refresh(reverted_at)
    third = household.events()[2]
    assert third["data"]["revision"] == 3
    assert third["data"]["supersedes"] == correction["event_id"]
    assert third["event_id"] != original["event_id"]


@pytest.mark.parametrize("stored_by_earlier_release", [False, True])
@pytest.mark.parametrize("unattended", [False, True])
def test_corrected_mapping_is_a_revision_even_with_the_same_values(
    household: Household, stored_by_earlier_release: bool, unattended: bool
) -> None:
    publish = household.run if unattended else household.refresh
    household.profile = _profile(decision_months=["2026-01"])
    household.snapshot({"2026-01": _month("30.0", "2026-01")})
    publish()
    [first] = household.events()
    if stored_by_earlier_release:
        with closing(sqlite3.connect(household.settings.resolved_config_database_path)) as db:
            db.execute(
                "UPDATE assessment_outcome_revisions"
                " SET envelope = json_remove(envelope, '$.source_mapping_ref')"
            )
            db.commit()
    publish(NOW + timedelta(minutes=1))
    assert household.events() == [first]

    entities = {"battery_savings": SAVINGS_ENTITY, "grid_power_kw": "sensor.synthetic_grid"}
    household.profile = _profile(decision_months=["2026-01"], entity_map=entities)
    publish(NOW + timedelta(minutes=2))
    before, corrected = household.events()
    assert before == first
    assert corrected["data"]["supersedes"] == first["event_id"]
    assert corrected["data"]["correction"] == {"reason": "source_mapping_corrected"}
    assert corrected["data"]["estimates"] == first["data"]["estimates"]
    assert "synthetic_grid" not in json.dumps(corrected)
    assert "source_mapping_ref" not in corrected["data"]
    publish(NOW + timedelta(minutes=3))
    assert len(household.events()) == 2


@pytest.mark.parametrize("unattended", [False, True])
def test_month_taken_out_of_the_profile_is_withdrawn_and_can_return(
    household: Household, unattended: bool
) -> None:
    publish = household.run if unattended else household.refresh
    both, one = (_profile(decision_months=months) for months in (["2026-01", "2026-02"], ["2026-02"]))
    household.profile = both
    household.snapshot(
        {"2026-01": _month("30.0", "2026-01"), "2026-02": _month("55.0", "2026-02")}
    )
    publish()
    january, february = household.events()

    household.profile = one
    for minute in (1, 2):
        publish(NOW + timedelta(minutes=minute))
        kept, withdrawn, other = household.events()
        assert (kept, other) == (january, february)
    data = withdrawn["data"]
    assert data["supersedes"] == january["event_id"]
    assert data["result"] == data["evidence_status"] == "withdrawn"
    assert data["gaps"]["reason_codes"] == ["month_not_in_profile"]
    assert data["estimates"] == {"claimed": False, "values": []}
    assert set(data) == set(january["data"])

    # A profile that cannot be read says nothing about which months count.
    household.profile = BatteryPlanProfileResolution(None, "invalid")
    publish(NOW + timedelta(minutes=3))
    assert len(household.events()) == 3

    household.profile = both
    publish(NOW + timedelta(minutes=4))
    returned = household.events()[2]["data"]
    assert returned["supersedes"] == withdrawn["event_id"]
    assert returned["result"] == january["data"]["result"]
    assert "correction" not in returned


def test_month_dropped_before_the_upgrade_is_withdrawn_by_the_next_run(
    household: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    household.profile = _profile(decision_months=["2026-01", "2026-02"])
    household.snapshot(
        {"2026-01": _month("30.0", "2026-01"), "2026-02": _month("55.0", "2026-02")}
    )
    household.run()
    household.profile = _profile(first_decision_month="2026-02", decision_months=["2026-02"])
    with monkeypatch.context() as earlier:
        earlier.setattr(BatteryPlanProfileResolution, "excludes", lambda self, month: False)
        household.run(NOW + timedelta(minutes=1))
    assert len(household.events()) == 2
    result = household.run(NOW + timedelta(minutes=2))
    assert result["status"] == "published" and len(result["assessment_events"]) == 1
    assert household.run(NOW + timedelta(minutes=3))["status"] == "unchanged"


def test_event_id_is_reproducible_from_the_result_alone(tmp_path: Path) -> None:
    ids = []
    for name, at in (("a", NOW), ("b", NOW + timedelta(hours=7))):
        household = Household(tmp_path / name)
        household.profile = _profile(decision_months=["2026-01"])
        household.snapshot({"2026-01": _month("30.0", "2026-01")}, at=at)
        household.refresh(at)
        ids.append(household.events()[0]["event_id"])
    assert ids[0] == ids[1]


def test_missing_profile_is_not_logged_as_an_assessment(household: Household) -> None:
    household.profile = BatteryPlanProfileResolution(None, "invalid")
    result = household.refresh()
    assert result["outcomes"][0]["reason_codes"] == ["source_profile_invalid"]
    assert household.events() == []

    # Once a result is published, a broken profile no longer replaces it.
    household.profile = _profile(decision_months=["2026-01"])
    household.snapshot({"2026-01": _month("30.0", "2026-01")})
    household.refresh()
    before, rows = household.events(), household.rows()
    household.profile = BatteryPlanProfileResolution(None, "invalid")
    assert household.refresh()["profile_status"] == "invalid"
    assert (household.events(), household.rows()) == (before, rows)


def test_decision_envelopes_are_unchanged_by_assessments(household: Household) -> None:
    record = record_decision(
        household.control_plane,
        definition_lookup=definition_lookup,
        subject_reader=SubjectTable(battery_row()).read,
        request=DecisionRequest(
            decision_key=KEY,
            subject_period="2026-01",
            outcome="keep_current_plan",
            rationale="Keep.",
        ),
        actor=OPERATOR,
        now=DECIDED_AT,
    )
    before = json.dumps(household.events())
    household.profile = _profile(decision_months=["2026-01"])
    household.snapshot({"2026-01": _month("30.0", "2026-01")})
    transformation, _ = household.services(NOW)
    transformation.refresh_publications(["mart_battery_plan_outcome"])
    rows = get_battery_plan_outcome(transformation.store)
    transformation.store.close()
    record_assessment_outcomes(household.control_plane, rows, [])
    events = household.events()
    assert json.dumps(events[:1]) == before
    assert len(events) == 2
    assert household.events(decision_key="electricity_contract_keep_or_switch") == []

    # Pinned from the exporter before assessments were added to the feed.
    assert record.commitment is not None
    pinned = replace(
        record,
        decision_id="dec_pinned",
        commitment=replace(
            record.commitment,
            decision_id="dec_pinned",
            # As 0.2.0 fingerprinted the same row.
            evidence_fingerprint="evf_c59b89ece379a1e0f31c5c5c",
        ),
    )
    assert build_outcome_references(pinned, [], [])[0]["event_id"] == "hla_outref_58552a003a3720bdd9ebaea017"


def test_worker_export_and_log_contract(household: Household, tmp_path: Path) -> None:
    household.profile = _profile(decision_months=["2026-01"])
    household.snapshot({"2026-01": _month("30.0", "2026-01")})
    household.refresh()
    output = io.StringIO()
    args = build_parser().parse_args(["export-outcome-references", "--latest-only"])
    runtime: Any = SimpleNamespace(config_repository=household.control_plane, output=output)
    assert handle_export_outcome_references(args, runtime) == 0
    assert json.loads(output.getvalue())["events"] == household.events()

    assert_assessment_outcome_log_behaviour(IngestionConfigRepository(tmp_path / "log.db"))


def test_concurrent_revision_is_compared_again(household: Household) -> None:
    household.profile = _profile(decision_months=["2026-01"])
    household.snapshot({"2026-01": _month("30.0", "2026-01")})
    transformation, _ = household.services(NOW)
    transformation.refresh_publications(["mart_battery_plan_outcome"])
    rows = get_battery_plan_outcome(transformation.store)
    transformation.store.close()
    changed = [{**rows[0], "verdict": "benefit_estimated"}]
    store = household.control_plane
    [racing] = pending_assessment_revisions(store, changed, [], recorded_at=NOW)
    original_append = store.append_assessment_outcome_revision
    calls = []

    def append(revision: Any) -> bool:
        if not calls:
            calls.append(original_append(racing))
        return original_append(revision)

    store.append_assessment_outcome_revision = append  # type: ignore[method-assign]
    [recorded] = record_assessment_outcomes(store, rows, [])
    last = store.list_assessment_outcome_revisions()[-1]
    assert (last.event_id, last.revision, last.supersedes) == (recorded, 2, racing.event_id)


# --- Outcome B: month selection --------------------------------------------


def test_closed_months_with_evidence_are_assessed_without_a_month_list(
    household: Household,
) -> None:
    household.snapshot(
        {
            "2024-11": _month("10.0", "2024-11"),  # older than the lookback
            "2025-12": _month("20.0", "2025-12"),
            "2026-02": _month("30.0", "2026-02"),  # January: no evidence
            "2026-03": _month("55.0", "2026-03"),
            "2026-04": _month("5.0", "2026-04"),  # still open
        }
    )
    household.refresh()
    rows = household.rows()
    assert sorted(rows) == ["2025-12", "2026-02", "2026-03"]
    assert {row["evidence_status"] for row in rows.values()} == {"qualified"}


def test_latest_closed_month_without_evidence_states_the_gap(household: Household) -> None:
    household.snapshot({"2026-02": _month("30.0", "2026-02")})
    household.refresh()
    rows = household.rows()
    assert sorted(rows) == ["2026-02", "2026-03"]
    assert rows["2026-03"]["verdict"] == "insufficient_evidence"
    assert rows["2026-03"]["estimated_savings_eur"] is None


def test_first_decision_month_selects_every_closed_month_since(household: Household) -> None:
    household.profile = _profile(first_decision_month="2025-12")
    household.snapshot({"2026-02": _month("30.0", "2026-02")})
    household.refresh()
    assert sorted(household.rows()) == ["2025-12", "2026-01", "2026-02", "2026-03"]


def test_explicit_months_keep_working_and_win(household: Household) -> None:
    household.profile = _profile(decision_months=["2026-01"], first_decision_month="2025-12")
    household.snapshot({m: _month("30.0", m) for m in ("2026-01", "2026-02", "2026-03")})
    household.refresh()
    assert sorted(household.rows()) == ["2026-01"]


@pytest.mark.parametrize("value", ["2026-13", "2026-1", "202601", "0001-01", 202601, ""])
def test_malformed_first_decision_month_is_an_invalid_profile(value: object) -> None:
    assert _profile(first_decision_month=value).status == "invalid"


# --- Outcome B: unattended step --------------------------------------------


def test_unattended_step_publishes_once_and_then_writes_nothing(household: Household) -> None:
    months = {"2026-02": _month("30.12345", "2026-02"), "2026-03": _month("55.0", "2026-03")}
    household.snapshot(months)
    assert household.run()["status"] == "published"
    assert household.write_sessions == 1
    published = household.rows()
    events = household.events()
    assert len(events) == 2

    # New source runs, unchanged result: no write handle, same rows, same feed.
    for hours in (6, 12):
        later = NOW + timedelta(hours=hours)
        household.snapshot(months, at=later)
        assert household.run(later)["status"] == "unchanged"
    assert household.write_sessions == 1
    assert household.rows() == published
    assert household.events() == events


def test_unattended_correction_leaves_other_months_untouched(household: Household) -> None:
    months = {"2026-02": _month("30.0", "2026-02"), "2026-03": _month("55.0", "2026-03")}
    household.snapshot(months)
    household.run()
    before = household.rows()
    later = NOW + timedelta(days=1)
    household.snapshot({**months, "2026-03": _month("40.0", "2026-03")}, at=later)
    result = household.run(later)
    assert result["changed_months"] == ["2026-03"]
    after = household.rows()
    assert after["2026-02"] == before["2026-02"]
    assert after["2026-03"]["verdict"] == "no_benefit_estimated"
    assert household.events()[-1]["data"]["revision"] == 2


def test_new_closed_month_is_picked_up_after_the_source_settles(household: Household) -> None:
    march = {"2026-03": _month("55.0", "2026-03")}
    household.snapshot(march)
    household.run()
    # 1 May 00:10 in Helsinki: April has closed but one window is missing.
    midnight = datetime(2026, 4, 30, 21, 10, tzinfo=UTC)
    partial = {**_month("20.0", "2026-04"), "processed_window_count": 8639}
    household.snapshot({**march, "2026-04": partial}, at=midnight)
    result = household.run(midnight)
    assert (result["status"], result["waiting_months"]) == ("unchanged", ["2026-04"])
    assert sorted(household.rows()) == ["2026-03"]

    settled = midnight + timedelta(minutes=15)
    household.snapshot({**march, "2026-04": _month("20.0", "2026-04")}, at=settled)
    assert household.run(settled)["changed_months"] == ["2026-04"]
    assert len(household.events()) == 2

    # A month that is still incomplete a day later is published as such.
    june = datetime(2026, 6, 2, 9, 0, tzinfo=UTC)
    household.snapshot(march, at=june)
    household.run(june)
    assert household.rows()["2026-05"]["verdict"] == "insufficient_evidence"


@pytest.mark.parametrize("outage", ["stale", "unavailable", "month_dropped"])
def test_unreadable_source_does_not_overturn_a_published_month(
    household: Household, outage: str
) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    before = household.rows()
    later = NOW + timedelta(hours=6)
    if outage == "unavailable":
        household.unavailable(at=later)
    elif outage == "month_dropped":
        household.snapshot({"2026-04": _month("1.0", "2026-04")}, at=later)
    result = household.run(later)
    assert result["status"] == "unchanged"
    assert result["retained_months"] == ["2026-03"]
    assert household.rows() == before
    assert len(household.events()) == 1


def test_unpublished_month_waits_for_a_stale_source_but_not_forever(
    household: Household,
) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")}, at=NOW - timedelta(hours=1))
    runner = household.runner()
    first = runner.maybe_run(now=NOW)
    assert first is not None and first["waiting_months"] == ["2026-03"]
    assert household.write_sessions == 0
    # Retried after 15 minutes instead of the six-hour interval.
    assert runner.maybe_run(now=NOW + timedelta(minutes=14)) is None
    assert runner.maybe_run(now=NOW + timedelta(minutes=15)) is not None
    household.now = NOW + timedelta(hours=25)
    last = runner.maybe_run(now=household.now)
    assert last is not None and last["status"] == "published"
    [event] = household.events()
    assert event["data"]["result"] == "insufficient_evidence"
    assert event["data"]["gaps"]["reason_codes"] == ["source_measurements_stale"]


def test_unfinished_publication_is_completed_on_the_next_run(household: Household) -> None:
    """Marts written, log not: a crash there must not hide the result."""
    household.profile = _profile(decision_months=["2026-01"])
    household.snapshot({"2026-01": _month("30.0", "2026-01")})
    transformation, _ = household.services(NOW)
    transformation.refresh_publications(["mart_battery_plan_outcome"])
    transformation.store.close()
    assert household.events() == []
    before = household.rows()
    assert household.run()["status"] == "published"
    assert len(household.events()) == 1
    assert household.rows() == before
    assert household.run()["status"] == "unchanged"


def test_step_is_off_or_harmless_without_a_usable_profile(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    assert household.runner(assessment_interval_seconds=0).maybe_run(now=NOW) is None
    household.profile = BatteryPlanProfileResolution(None, "unconfigured")
    assert household.runner().maybe_run(now=NOW) is None
    household.profile = BatteryPlanProfileResolution(None, "invalid")
    assert household.run() == {"status": "profile_invalid"}
    assert household.write_sessions == 0
    assert household.events() == []


def test_missing_warehouse_is_not_created(household: Household) -> None:
    assert household.run()["status"] == "no_warehouse"
    assert not household.path.exists()


@pytest.mark.parametrize("stage", ["build", "publish"])
def test_failure_is_contained_closes_the_handle_and_is_retried(
    household: Household, stage: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    runner = household.runner()

    def busy(*args: Any, **kwargs: Any) -> Any:
        raise WarehouseBusyError("warehouse.duckdb", 1, RuntimeError("lock"))

    with monkeypatch.context() as patch:
        if stage == "build":
            patch.setattr(runner, "_build_services", busy)
        else:
            patch.setattr(
                "apps.worker.battery_plan_assessment.record_assessment_outcomes", busy
            )
        result = runner.maybe_run(now=NOW)
    assert result is not None and result["status"] == "failed"
    # The write handle was released: this process can open the file again.
    DuckDBStore.open(str(household.path), lock_retry_attempts=1).close()
    retried_at = NOW + timedelta(minutes=15)
    household.snapshot({"2026-03": _month("55.0", "2026-03")}, at=retried_at)
    retried = runner.maybe_run(now=retried_at)
    assert retried is not None and retried["status"] == "published"
    assert len(household.events()) == 1


def test_other_process_writing_the_warehouse_delays_the_step(household: Household) -> None:
    """The API process may hold DuckDB's write lock: the step gives way."""
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    writer = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import duckdb, sys; c = duckdb.connect(sys.argv[1]); print('held', flush=True);"
            " sys.stdin.read()",
            str(household.path),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert writer.stdout is not None
        assert writer.stdout.readline().strip() == "held"
        result = household.run()
        assert result["status"] == "failed"
        assert "WarehouseBusyError" in result["error"]
    finally:
        writer.communicate()
    assert household.run()["status"] == "published"


def test_numbers_read_back_from_the_mart_compare_equal(household: Household) -> None:
    """Rounding must match DuckDB's, or every run would rewrite the marts."""
    for index, value in enumerate(("0.00005", "2.00015", "-1.00005", "1.99995")):
        at = NOW + timedelta(hours=index)
        household.snapshot({"2026-03": _month(value, "2026-03")}, at=at, cost="7.12345")
        household.run(at)
        assert household.run(at)["status"] == "unchanged", value
        assert household.rows()["2026-03"]["estimated_savings_eur"] is not None
        assert isinstance(household.rows()["2026-03"]["estimated_savings_eur"], Decimal)


def _watch(
    household: Household, monkeypatch: pytest.MonkeyPatch, profile: Callable[[], str] | None
) -> tuple[int, dict[str, Any]]:
    if profile is None:
        monkeypatch.delenv(BATTERY_PLAN_PROFILE_ENV, raising=False)
    else:
        monkeypatch.setenv(BATTERY_PLAN_PROFILE_ENV, profile())
    output = io.StringIO()
    code = main(
        ["watch-schedule-dispatches", "--worker-id", "w", "--max-iterations", "1"],
        stdout=output,
        stderr=io.StringIO(),
        settings=household.settings,
    )
    return code, json.loads(output.getvalue())


def test_watch_loop_assesses_closed_months_end_to_end(
    household: Household, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    now = datetime.now(UTC)
    first = now.astimezone(UTC).replace(day=1) - timedelta(days=45)
    month = first.strftime("%Y-%m")
    household.snapshot({month: {**_month("30.0", month)}}, at=now)

    code, payload = _watch(household, monkeypatch, None)
    assert code == 0 and "battery_plan_assessment" not in payload
    assert household.events() == []

    def profile() -> str:
        path = tmp_path / "profile.json"
        path.write_text(
            json.dumps(
                {
                    "entity_map": {"battery_savings": SAVINGS_ENTITY},
                    "household_timezone": TIMEZONE,
                }
            )
        )
        return str(path)

    code, payload = _watch(household, monkeypatch, profile)
    assert code == 0
    assert payload["battery_plan_assessment"]["status"] == "published"
    assert month in {event["data"]["assessment_ref"]["month"] for event in household.events()}
    code, payload = _watch(household, monkeypatch, profile)
    assert payload["battery_plan_assessment"]["status"] == "unchanged"


def test_watch_loop_survives_a_failing_assessment(
    household: Household, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    household.path.write_text("not a database")

    def profile() -> str:
        path = tmp_path / "profile.json"
        path.write_text(
            json.dumps(
                {
                    "entity_map": {"battery_savings": SAVINGS_ENTITY},
                    "household_timezone": TIMEZONE,
                }
            )
        )
        return str(path)

    code, payload = _watch(household, monkeypatch, profile)
    assert code == 0
    assert payload["battery_plan_assessment"]["status"] == "failed"
    assert payload["worker_heartbeat"]["status"] == "idle"


# --- Review follow-ups: what readers are told, and what is never overturned ---


def _api(household: Household, now: datetime = NOW) -> dict[str, Any]:
    transformation, reporting = household.services(now)
    try:
        client = TestClient(
            create_app(
                AccountTransactionService(
                    landing_root=household.settings.landing_root,
                    metadata_repository=RunMetadataRepository(
                        household.settings.metadata_database_path
                    ),
                ),
                config_repository=household.control_plane,
                transformation_service=transformation,
                reporting_service=reporting,
            )
        )
        response = client.get("/reports/battery-plan-outcome")
        assert response.status_code == 200, response.text
        return response.json()
    finally:
        transformation.store.close()


def _sql(household: Household, *statements: str) -> None:
    store = DuckDBStore.open(str(household.path))
    for statement in statements:
        store.execute(statement)
    store.close()


def _as_written_by_v0_1_9(household: Household) -> None:
    """v0.1.9 stated March's saving whatever the verdict, and February's coverage as 0."""
    _sql(
        household,
        "UPDATE mart_battery_plan_outcome SET estimated_savings_eur = 55,"
        " estimated_net_benefit_eur = 6 WHERE decision_month = '2026-03'",
        "UPDATE mart_battery_plan_outcome_values SET is_missing = false, note = NULL,"
        " value_numeric = CASE value_key WHEN 'estimated_savings_eur' THEN 55 ELSE 6 END"
        " WHERE decision_month = '2026-03' AND value_role = 'estimate' AND note LIKE 'Withheld%'",
        "UPDATE mart_battery_plan_outcome SET missing_fields_json ="
        " replace(missing_fields_json, ',\"coverage_pct\"', '') WHERE decision_month = '2026-02'",
        "UPDATE mart_battery_plan_outcome_values SET is_missing = false, value_numeric = 0"
        " WHERE decision_month = '2026-02' AND value_key = 'coverage_pct'",
    )
    assert "coverage_pct" not in household.rows()["2026-02"]["missing_fields_json"]


def _assert_withheld(payload: dict[str, Any], month: str) -> None:
    [row] = [item for item in payload["rows"] if item["decision_month"] == month]
    assert row["verdict"] == "insufficient_evidence"
    assert row["estimated_savings_eur"] is None
    assert row["estimated_net_benefit_eur"] is None
    estimates = [
        item
        for item in payload["values"]
        if item["decision_month"] == month and item["value_role"] == "estimate"
    ]
    assert estimates
    for item in estimates:
        assert item["value_numeric"] is None and item["is_missing"] is True


@pytest.mark.parametrize("old_rows", [False, True])
def test_api_withholds_the_saving_of_an_insufficient_month(
    household: Household, old_rows: bool
) -> None:
    household.profile = _profile(decision_months=["2026-02", "2026-03"])
    household.snapshot({"2026-03": _month("55.0", "2026-03", skipped=916)})
    household.refresh()
    if old_rows:
        _as_written_by_v0_1_9(household)
    payload = _api(household)
    _assert_withheld(payload, "2026-03")
    rows = {row["decision_month"]: row for row in payload["rows"]}
    assert float(rows["2026-03"]["coverage_pct"]) == pytest.approx(89.7263)
    # Nobody attested February: unknown, not 0%.
    assert rows["2026-02"]["coverage_pct"] is None
    [coverage] = [
        item
        for item in payload["values"]
        if item["decision_month"] == "2026-02" and item["value_key"] == "coverage_pct"
    ]
    assert coverage["value_numeric"] is None and coverage["is_missing"] is True


def test_rows_of_v0_1_9_are_corrected_without_a_spurious_revision(household: Household) -> None:
    household.profile = _profile(decision_months=["2026-02", "2026-03"])
    household.snapshot({"2026-03": _month("55.0", "2026-03", skipped=916)})
    household.refresh()
    events = household.events()
    before = household.rows()
    _as_written_by_v0_1_9(household)
    result = household.run()
    assert result["changed_months"] == ["2026-02", "2026-03"]
    assert household.rows() == before
    assert household.events() == events
    assert household.run()["status"] == "unchanged"


def test_a_real_saving_is_still_stated(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    payload = _api(household)
    assert float(payload["rows"][0]["estimated_savings_eur"]) == 55
    assert float(payload["rows"][0]["coverage_pct"]) == 100
    assert payload["source_checks"] == []


def test_kept_month_says_so_on_the_api_and_in_the_feed(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    [published] = household.events()
    assert published["source_check"] is None
    assert published["data"]["gaps"]["source_freshness_at_assessment"] == "fresh"

    later = NOW + timedelta(hours=6)
    household.run(later)
    [check] = _api(household)["source_checks"]
    source_end = (NOW - timedelta(minutes=5)).isoformat()
    assert (check["month"], check["state"]) == ("2026-03", "kept")
    assert check["kept_from_assessed_at"] == household.rows()["2026-03"]["assessed_at"]
    assert check["source_not_current_since"] == source_end
    assert check["message"] == (
        "Kept from the assessment of 2026-04-10 12:00 UTC. "
        "The source has not been current since 2026-04-10 11:55 UTC."
    )
    # The event itself, its id included, is untouched.
    [event] = household.events()
    assert event.pop("source_check") == check
    published.pop("source_check")
    assert event == published

    # An unavailable source reports no period end; the known one is carried on.
    household.unavailable(at=later + timedelta(hours=1))
    household.run(later + timedelta(hours=1))
    [check] = _api(household)["source_checks"]
    assert check["source_not_current_since"] == source_end
    assert check["first_seen_at"] == later.isoformat()

    back = later + timedelta(hours=2)
    household.snapshot({"2026-03": _month("55.0", "2026-03")}, at=back)
    assert household.run(back)["status"] == "unchanged"
    assert _api(household)["source_checks"] == []
    assert household.events()[0]["source_check"] is None


def test_kept_note_sits_on_the_newest_revision_only(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    corrected = NOW + timedelta(hours=1)
    household.snapshot({"2026-03": _month("52.0", "2026-03")}, at=corrected)
    household.run(corrected)
    household.run(corrected + timedelta(hours=6))
    old, new = household.events()
    assert old["source_check"] is None
    assert new["source_check"]["state"] == "kept"


def test_month_the_source_dropped_is_not_called_a_stale_source(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    later = NOW + timedelta(hours=6)
    household.snapshot({"2026-04": _month("1.0", "2026-04")}, at=later)
    household.run(later)
    [check] = _api(household)["source_checks"]
    assert check["source_not_current_since"] is None
    assert "no longer reports this month" in check["message"]


def test_manual_refresh_answers_the_kept_note(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    later = NOW + timedelta(hours=6)
    household.run(later)
    household.refresh(later)
    assert household.rows()["2026-03"]["verdict"] == "insufficient_evidence"
    assert _api(household)["source_checks"] == []


@pytest.mark.parametrize("name", ["Europe/Helsinky", "Europe", "", "../etc/passwd"])
def test_unknown_timezone_overturns_nothing(household: Household, name: str) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    rows, events = household.rows(), household.events()
    household.profile = _profile(household_timezone=name)
    assert household.profile.status == "invalid"
    assert household.run() == {"status": "profile_invalid"}
    household.refresh()
    assert (household.rows(), household.events()) == (rows, events)


@pytest.mark.parametrize(
    "entity_map",
    [
        {"grid_power_kw": "sensor.a"},
        {"battery_savings": "sensor.a", "grid_power_kw": "sensor.a"},
    ],
)
def test_broken_entity_mapping_keeps_published_months(
    household: Household, entity_map: dict[str, str]
) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    rows = household.rows()
    household.profile = _profile(entity_map=entity_map)
    assert household.run()["retained_months"] == ["2026-03"]
    assert household.rows() == rows
    [check] = _api(household)["source_checks"]
    assert "mapping cannot be used" in check["message"]


def test_open_month_in_the_list_is_skipped_until_it_closes(household: Household) -> None:
    household.profile = _profile(decision_months=["2026-03", "2026-04"])
    months = {m: _month("55.0", m) for m in ("2026-03", "2026-04")}
    for hours in range(3):
        at = NOW + timedelta(hours=hours)
        household.snapshot(months, at=at)
        household.run(at)
        household.refresh(at)
    assert sorted(household.rows()) == ["2026-03"]
    assert len(household.events()) == 1
    may = datetime(2026, 5, 2, 9, 0, tzinfo=UTC)
    household.snapshot(months, at=may)
    assert household.run(may)["changed_months"] == ["2026-04"]


@pytest.mark.parametrize("month", ["2026-13", "2026-1", "latest", "", 202601])
def test_malformed_month_in_the_list_is_an_invalid_profile(month: object) -> None:
    assert _profile(decision_months=["2026-01", month]).status == "invalid"


@pytest.mark.parametrize(
    "selection", [{"first_decision_month": "2027-01"}, {"decision_months": ["2027-01"]}]
)
def test_selection_without_a_closed_month_leaves_the_marts(
    household: Household, selection: dict[str, Any]
) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    rows, events = household.rows(), household.events()
    household.profile = _profile(**selection)
    assert household.run()["status"] == "no_closed_month"
    household.refresh()
    assert (household.rows(), household.events()) == (rows, events)


def test_source_wait_ends_although_the_worker_restarts(household: Household) -> None:
    """Every ``run`` is a new runner, as after a restart."""
    household.snapshot({"2026-03": _month("55.0", "2026-03")}, at=NOW - timedelta(hours=1))
    for hours in (0, 10, 20):
        result = household.run(NOW + timedelta(hours=hours))
        assert (result["status"], result["waiting_months"]) == ("unchanged", ["2026-03"])
    payload = _api(household)
    assert payload["rows"] == []
    [check] = payload["source_checks"]
    assert (check["state"], check["first_seen_at"]) == ("waiting", NOW.isoformat())
    assert check["message"].startswith("Not published yet. The source has not been current")

    assert household.run(NOW + timedelta(hours=25))["status"] == "published"
    assert household.rows()["2026-03"]["verdict"] == "insufficient_evidence"
    assert _api(household)["source_checks"] == []


def test_result_of_an_unfinished_run_survives_a_changed_source(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    transformation, _ = household.services(NOW)
    transformation.refresh_publications(["mart_battery_plan_outcome"])
    transformation.store.close()
    assert household.events() == []  # crashed before the log

    later = NOW + timedelta(hours=1)
    household.snapshot({"2026-03": _month("52.0", "2026-03")}, at=later)
    household.run(later)
    first, second = household.events()
    assert second["data"]["supersedes"] == first["event_id"]
    assert [
        float(event["data"]["estimates"]["values"][0]["value"]) for event in (first, second)
    ] == [55, 52]


# --- Second review: decisions saved on v0.1.9, and an unusable profile --------

GAPS = ("monthly_window_counters_incomplete",)


def _decide(household: Household, month: str = "2026-03", **kwargs: Any) -> Any:
    transformation, reporting = household.services(NOW)
    try:
        return record_decision(
            household.control_plane,
            definition_lookup=get_decision_definition,
            subject_reader=lambda key, period: read_decision_subject(key, reporting, period),
            request=DecisionRequest(
                decision_key=KEY,
                subject_period=month,
                outcome="keep_current_plan",
                rationale="Keep.",
                **kwargs,
            ),
            actor=OPERATOR,
            now=NOW,
        )
    finally:
        transformation.store.close()


@contextmanager
def _release_v0_1_9(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Rows and decisions state the source's figure whatever the verdict."""

    def disclose(summary: Any, values: Any) -> Any:
        return dict(summary), [dict(value) for value in values]

    with monkeypatch.context() as patch:
        patch.setattr(battery_plan_outcome, "disclose_outcome", disclose)
        patch.setattr(reporting_service, "outcome_rows_for_readers", lambda rows: rows)
        patch.setattr(reporting_service, "outcome_values_for_readers", lambda rows, values: values)
        patch.setattr(
            household_decisions,
            "BATTERY_PLAN_OUTCOME_PUBLICATION",
            replace(household_decisions.BATTERY_PLAN_OUTCOME_PUBLICATION, schema_version="1.0.0"),
        )
        patch.setattr(
            DecisionDefinition,
            "comparable_evidence",
            lambda self, components, *verdicts: components,
            raising=False,
        )
        yield


def _superseded(household: Household, decision: Any) -> list[dict[str, Any]]:
    return [
        json.loads(event.details)
        for event in household.control_plane.list_decision_lifecycle_events(decision.decision_id)
        if event.event_kind == "evidence_superseded"
    ]


def _decided_on_v0_1_9(household: Household, monkeypatch: pytest.MonkeyPatch) -> Any:
    household.snapshot({"2026-03": _month("60.0", "2026-03", skipped=916)})
    with _release_v0_1_9(monkeypatch):
        household.refresh()
        assert float(household.rows()["2026-03"]["estimated_savings_eur"]) == 60
        decision = _decide(household, evidence_gaps_acknowledged=GAPS)
    pinned = json.loads(decision.commitment.evidence_components)
    assert pinned["source_windows"]["estimated_savings_eur"] == "60"
    return decision


def test_withholding_a_saving_does_not_supersede_a_decision(
    household: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    decision = _decided_on_v0_1_9(household, monkeypatch)
    feed = [event for event in household.events() if event["data"].get("decision_ref")]
    assert household.run()["changed_months"] == ["2026-03"]
    assert household.rows()["2026-03"]["estimated_savings_eur"] is None
    assert _superseded(household, decision) == []

    # Back to v0.1.9, which states the figure again, and forward once more.
    later = NOW + timedelta(minutes=1)
    with _release_v0_1_9(monkeypatch):
        household.refresh(later)
        assert _superseded(household, decision) == []
    household.run(later)
    household.refresh(later + timedelta(minutes=1))
    assert _superseded(household, decision) == []
    assert [e for e in household.events() if e["data"].get("decision_ref")] == feed


def test_correction_recorded_by_v0_1_9_is_not_recorded_again(
    household: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    decision = _decided_on_v0_1_9(household, monkeypatch)
    corrected = NOW + timedelta(minutes=10)
    household.snapshot({"2026-03": _month("61.0", "2026-03", skipped=900)}, at=corrected)
    with _release_v0_1_9(monkeypatch):
        household.refresh(corrected)
    forget_announced_evidence(household.settings.resolved_config_database_path.parent)
    assert len(_superseded(household, decision)) == 1
    household.run(corrected)
    # A refresh gives the same result a new row; it is still the same correction.
    household.refresh(corrected + timedelta(minutes=1))
    assert len(_superseded(household, decision)) == 1

    # The next real correction is a new one.
    again = NOW + timedelta(minutes=20)
    household.snapshot({"2026-03": _month("61.0", "2026-03", skipped=800)}, at=again)
    household.run(again)
    assert len(_superseded(household, decision)) == 2


def test_real_changes_still_supersede_a_v0_1_9_decision(
    household: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    decision = _decided_on_v0_1_9(household, monkeypatch)
    # The source completes the month and offers the same figure.
    later = NOW + timedelta(minutes=5)
    household.snapshot({"2026-03": _month("60.0", "2026-03")}, at=later)
    household.run(later)
    [details] = _superseded(household, decision)
    assert details["verdict_before"] == "insufficient_evidence"
    assert details["verdict_after"] == "benefit_estimated"
    assert "verdict_changed" in details["triggered_reviews"]


@pytest.mark.parametrize(
    ("before", "after", "changed"),
    [
        (("insufficient_evidence", "60"), ("insufficient_evidence", None), False),
        (("insufficient_evidence", None), ("insufficient_evidence", "60"), False),
        # The same figure on both sides, and only the verdict differs.
        (("insufficient_evidence", "60"), ("benefit_estimated", "60"), True),
        # Insufficient through age alone: the same evidence, only withheld.
        (("benefit_estimated", "60"), ("insufficient_evidence", None), False),
        (("benefit_estimated", "60"), ("benefit_estimated", "61"), True),
        (("benefit_estimated", "60"), ("benefit_estimated", "60"), False),
    ],
)
def test_only_a_withheld_saving_is_left_out_of_the_comparison(
    before: tuple[str, str | None], after: tuple[str, str | None], changed: bool
) -> None:
    definition = get_decision_definition(KEY)
    assert definition is not None

    def side(saving: str | None, *verdicts: str) -> dict[str, Any]:
        components = {
            "source_windows": {"complete_window_count": "1", "estimated_savings_eur": saving}
        }
        return definition.comparable_evidence(components, *verdicts)

    assert (side(before[1], before[0], after[0]) != side(after[1], after[0])) is changed


def test_changed_saving_of_an_estimated_month_supersedes(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    decision = _decide(household)
    household.run()
    assert _superseded(household, decision) == []
    household.snapshot({"2026-03": _month("52.0", "2026-03")}, at=NOW + timedelta(minutes=5))
    household.run(NOW + timedelta(minutes=5))
    assert len(_superseded(household, decision)) == 1


def test_manual_refresh_supersedes_only_the_corrected_month(household: Household) -> None:
    household.profile = _profile(decision_months=["2026-02", "2026-03"])
    months = {"2026-02": _month("30.0", "2026-02"), "2026-03": _month("31.0", "2026-03")}
    household.snapshot(months)
    household.refresh()
    february, march = _decide(household, "2026-02"), _decide(household, "2026-03")
    # The source reports the same months again, as it does every few minutes.
    later = NOW + timedelta(hours=1)
    household.snapshot(months, at=later)
    trace = household.refresh(later)["decision_evidence_trace"]
    assert trace["counts"] == {"unchanged": 2}

    later = NOW + timedelta(hours=2)
    household.snapshot({**months, "2026-03": _month("60.0", "2026-03")}, at=later)
    trace = household.refresh(later)["decision_evidence_trace"]
    assert trace["counts"] == {"unchanged": 1, "superseded": 1}
    assert _superseded(household, february) == []
    assert len(_superseded(household, march)) == 1


def test_stale_manual_refresh_does_not_supersede_a_decision(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    decision = _decide(household)
    household.refresh(NOW + timedelta(hours=6))
    assert household.rows()["2026-03"]["verdict"] == "insufficient_evidence"
    assert _superseded(household, decision) == []


def test_estimated_month_that_loses_windows_supersedes(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    decision = _decide(household)
    later = NOW + timedelta(minutes=5)
    household.snapshot({"2026-03": _month("55.0", "2026-03", skipped=916)}, at=later)
    household.run(later)
    [details] = _superseded(household, decision)
    assert details["verdict_after"] == "insufficient_evidence"


@pytest.mark.parametrize("status", ["invalid", "unconfigured"])
def test_unusable_profile_is_announced_until_it_is_valid_again(
    household: Household, status: str, caplog: pytest.LogCaptureFixture
) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    assert _api(household)["assessments_stopped"] is None
    rows, events, good = household.rows(), household.events(), household.profile

    household.profile = BatteryPlanProfileResolution(None, status)
    found = NOW + timedelta(hours=1)
    household.run_if_any(found)
    household.run_if_any(found + timedelta(hours=6))  # a new process, as after a restart
    payload = _api(household)
    stopped = payload["assessments_stopped"]
    assert stopped["reason"] == f"profile_{status}"
    assert stopped["since"] == found.isoformat()
    assert stopped["checked_at"] == (found + timedelta(hours=6)).isoformat()
    assert "first seen 2026-04-10 13:00 UTC. Assessments have stopped" in stopped["message"]
    assert payload["source_checks"] == []
    assert (household.rows(), household.events()) == (rows, events)

    household.profile = good
    household.run(found + timedelta(hours=7))
    payload = _api(household)
    assert payload["assessments_stopped"] is None
    # The source went stale meanwhile; that note is separate.
    assert [check["state"] for check in payload["source_checks"]] == ["kept"]


def test_kept_notes_survive_a_broken_profile(household: Household) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    household.run()
    household.run(NOW + timedelta(hours=6))
    household.profile = BatteryPlanProfileResolution(None, "invalid")
    household.run(NOW + timedelta(hours=7))
    payload = _api(household)
    assert payload["assessments_stopped"] is not None
    assert [check["month"] for check in payload["source_checks"]] == ["2026-03"]
    [event] = household.events()
    assert event["source_check"]["state"] == "kept"


def test_profile_never_set_up_is_one_log_line_and_no_notice(
    household: Household, caplog: pytest.LogCaptureFixture
) -> None:
    household.profile = BatteryPlanProfileResolution(None, "unconfigured")
    runner = household.runner()
    with caplog.at_level(logging.INFO, logger="test"):
        for hours in (0, 6, 12):
            assert runner.maybe_run(now=NOW + timedelta(hours=hours)) is None
    [record] = caplog.records
    assert record.getMessage() == (
        f"{BATTERY_PLAN_PROFILE_ENV} is not set; battery-plan assessments are off"
    )
    assert _api(household)["assessments_stopped"] is None


def test_corrected_profile_is_noticed_without_waiting_for_the_interval(
    household: Household, caplog: pytest.LogCaptureFixture
) -> None:
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    good, household.profile = household.profile, BatteryPlanProfileResolution(None, "invalid")
    runner = household.runner()
    with caplog.at_level(logging.WARNING, logger="test"):
        runner.maybe_run(now=NOW)
        runner.maybe_run(now=NOW + timedelta(minutes=15))
    assert len(caplog.records) == 1
    household.profile = good
    household.now = NOW + timedelta(minutes=30)
    household.snapshot({"2026-03": _month("55.0", "2026-03")}, at=household.now)
    result = runner.maybe_run(now=household.now)
    assert result is not None and result["status"] == "published"


def _refresh_command(
    household: Household, monkeypatch: pytest.MonkeyPatch, profile: object
) -> tuple[int, dict[str, Any], str]:
    path = household.settings.data_dir / "profile.json"
    path.write_text(json.dumps(profile), encoding="utf-8")
    monkeypatch.setenv(BATTERY_PLAN_PROFILE_ENV, str(path))
    output, errors = io.StringIO(), io.StringIO()
    code = main(
        ["refresh-battery-plan-outcome"],
        stdout=output,
        stderr=errors,
        settings=household.settings,
    )
    return code, json.loads(output.getvalue()), errors.getvalue()


def test_manual_refresh_fails_and_claims_nothing_with_an_invalid_profile(
    household: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = {"entity_map": {"battery_savings": SAVINGS_ENTITY}, "household_timezone": TIMEZONE}
    household.snapshot({"2026-03": _month("55.0", "2026-03")})
    code, result, _ = _refresh_command(household, monkeypatch, good)
    assert (code, result["refreshed"]) == (0, ["mart_battery_plan_outcome"])
    rows = household.rows()

    code, result, errors = _refresh_command(
        household, monkeypatch, {**good, "household_timezone": "Europe/Helsinky"}
    )
    assert code == 1
    assert (result["refreshed"], result["published"]) == ([], [])
    assert result["profile_status"] == "invalid"
    assert BATTERY_PLAN_PROFILE_ENV in errors
    assert household.rows() == rows
    assert _api(household)["assessments_stopped"]["reason"] == "profile_invalid"

    # Nothing to assess is not a failure, but not a refresh either.
    code, result, _ = _refresh_command(
        household, monkeypatch, {**good, "first_decision_month": "2090-01"}
    )
    assert (code, result["refreshed"]) == (0, [])
    assert _api(household)["assessments_stopped"] is None
