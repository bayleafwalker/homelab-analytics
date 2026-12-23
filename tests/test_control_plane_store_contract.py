"""Authoritative control-plane contract coverage against the Postgres backend."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from packages.storage.control_plane import ControlPlaneStore
from packages.storage.postgres_ingestion_config import PostgresIngestionConfigRepository
from tests.control_plane_test_support import (
    assert_action_proposal_changes_feed,
    assert_action_proposal_resolution_is_exclusive,
    assert_action_proposal_store_behaviour,
    assert_assessment_outcome_log_behaviour,
    assert_auth_audit_behaviour,
    assert_control_plane_protocol_conformance,
    assert_control_plane_store_round_trip,
    assert_control_plane_store_update_behaviour,
    assert_decision_ledger_behaviour,
    assert_policy_registry_behaviour,
    assert_schedule_dispatch_behaviour,
    assert_schedule_dispatch_claim_is_exclusive,
    assert_schedule_dispatch_resilience_behaviour,
    assert_service_token_behaviour,
)
from tests.postgres_test_support import running_postgres_container

pytestmark = [pytest.mark.integration, pytest.mark.slow]


@pytest.fixture
def control_plane_store() -> Iterator[ControlPlaneStore]:
    """Canonical control-plane contract coverage runs only against Postgres."""
    with running_postgres_container() as dsn:
        yield PostgresIngestionConfigRepository(dsn, schema="control")


def test_control_plane_store_implements_aggregate_protocols(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_control_plane_protocol_conformance(control_plane_store)


def test_control_plane_store_round_trips_config_and_control_plane_entities(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_control_plane_store_round_trip(control_plane_store)


def test_control_plane_store_enqueues_due_schedules_and_respects_concurrency(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_schedule_dispatch_behaviour(control_plane_store)


def test_control_plane_store_renews_and_recovers_stale_dispatches(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_schedule_dispatch_resilience_behaviour(control_plane_store)


def test_control_plane_store_claims_dispatches_exclusively(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_schedule_dispatch_claim_is_exclusive(control_plane_store)


def test_control_plane_store_updates_entities_and_supports_manual_dispatch(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_control_plane_store_update_behaviour(control_plane_store)


def test_control_plane_store_records_and_filters_auth_audit_events(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_auth_audit_behaviour(control_plane_store)


def test_control_plane_store_manages_service_tokens(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_service_token_behaviour(control_plane_store)


def test_control_plane_store_manages_policy_definitions(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_policy_registry_behaviour(control_plane_store)


def test_control_plane_store_manages_decision_ledger(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_decision_ledger_behaviour(control_plane_store)
    assert_assessment_outcome_log_behaviour(control_plane_store)


def test_control_plane_store_persists_action_proposal_queue(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_action_proposal_store_behaviour(control_plane_store)
    assert_action_proposal_resolution_is_exclusive(control_plane_store)


def test_control_plane_store_serves_proposal_changes_feed_in_commit_order(
    control_plane_store: ControlPlaneStore,
) -> None:
    assert_action_proposal_changes_feed(control_plane_store)
