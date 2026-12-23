"""HLA-K04: exported revisions replay in recording order and never change."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import UUID

import pytest

from packages.application.use_cases.decision_evidence_trace import trace_evidence_corrections
from packages.application.use_cases.decision_ledger import (
    DecisionRequest,
    FollowUpRequest,
    load_serialized_decision,
    record_decision,
    record_follow_up,
)
from packages.application.use_cases.decision_outcome_reference import (
    build_outcome_references,
    latest_outcome_reference,
)
from packages.pipelines.household_decisions import snapshot_evidence_components
from packages.storage.decision_ledger import DecisionFollowUpRecord, DecisionLifecycleEvent
from packages.storage.ingestion_config import IngestionConfigRepository
from tests.decision_lifecycle_support import (
    DECIDED_AT,
    OPERATOR,
    SubjectTable,
    battery_row,
    definition_lookup,
    ledger,
)

DAY = timedelta(days=1)


@pytest.fixture
def store(tmp_path: Path) -> IngestionConfigRepository:
    return ledger(str(tmp_path))


def _decide(store: Any, table: SubjectTable) -> Any:
    return record_decision(
        store,
        definition_lookup=definition_lookup,
        subject_reader=table.read,
        request=DecisionRequest(
            decision_key="kotiakku_battery_plan_review",
            subject_period="2026-01",
            outcome="keep_current_plan",
            rationale="Keep.",
        ),
        actor=OPERATOR,
        now=DECIDED_AT,
    )


def _follow_up(
    store: Any, decision: Any, *, observed: int, recorded: int, value: str
) -> DecisionFollowUpRecord:
    return record_follow_up(
        store,
        decision_id=decision.decision_id,
        request=FollowUpRequest(
            observed_at=DECIDED_AT + observed * DAY,
            realized_result=f"Bills show {value}.",
            evidence_effect="confirmed_decision",
            realized_value_eur=Decimal(value),
            realized_value_status="observed",
        ),
        actor=OPERATOR,
        now=DECIDED_AT + recorded * DAY,
    )


def _correct_source(store: Any, table: SubjectTable, *, day: int) -> None:
    table.rows["2026-01"] = battery_row(assessment_id="bpo_b", tariff_snapshot_id="tariff-b")
    trace_evidence_corrections(
        store,
        definition_lookup=definition_lookup,
        subject_reader=table.read,
        snapshot_components=snapshot_evidence_components,
        now=DECIDED_AT + day * DAY,
    )


def test_late_entered_follow_up_adds_a_revision_and_answers_the_correction(
    store: IngestionConfigRepository,
) -> None:
    table = SubjectTable(battery_row())
    decision = _decide(store, table)
    _correct_source(store, table, day=60)
    _, exported = latest_outcome_reference(store, decision.decision_id)

    _follow_up(store, decision, observed=50, recorded=70, value="5")

    latest, revisions = latest_outcome_reference(store, decision.decision_id)
    assert revisions[: len(exported)] == exported
    assert len(revisions) == len(exported) + 1
    assert latest["supersedes"] == exported[-1]["event_id"]
    assert latest["cost"]["realized_value_eur"] == "5"
    # The review was made after the correction, so nothing is left to answer.
    lifecycle = load_serialized_decision(
        store, decision, today=(DECIDED_AT + 71 * DAY).date()
    )["lifecycle"]
    assert lifecycle["open_supersessions"] == []
    assert lifecycle["state"] != "review_required"


def test_same_time_follow_ups_keep_exported_events_and_show_the_newest_value(
    store: IngestionConfigRepository,
) -> None:
    decision = _decide(store, SubjectTable(battery_row()))
    # The second id sorts first, which used to decide the order of a tie.
    with patch(
        "packages.application.use_cases.decision_ledger.uuid.uuid4",
        side_effect=[UUID(int=9), UUID(int=1)],
    ):
        _follow_up(store, decision, observed=50, recorded=51, value="5")
        first, _ = latest_outcome_reference(store, decision.decision_id)
        _follow_up(store, decision, observed=50, recorded=52, value="-7")
    latest, revisions = latest_outcome_reference(store, decision.decision_id)
    assert first["event_id"] in {item["event_id"] for item in revisions}
    assert latest["cost"]["realized_value_eur"] == "-7"
    assert latest["supersedes"] == first["event_id"]


# Produced by release 0.2.0 from the same history.
RELEASED_EVENT_IDS = [
    "hla_outref_522239ddd08bcacf24235cf07c",
    "hla_outref_951a5d82d2fcb9e2e02d8c0e9d",
    "hla_outref_75c64d8f5544690c546efb4817",
    "hla_outref_7dea717c1a71fc72ab4a699c52",
    "hla_outref_6c78185b8814bf9c8e5c115f5b",
]


def test_history_of_an_earlier_release_keeps_its_ids_and_is_then_corrected(
    store: IngestionConfigRepository,
) -> None:
    with patch(
        "packages.application.use_cases.decision_ledger.uuid.uuid4", return_value=UUID(int=1)
    ):
        decision = _decide(store, SubjectTable(battery_row()))
    decision = replace(
        decision, commitment=replace(decision.commitment, evidence_fingerprint="evf_golden")
    )

    def follow_up(
        number: int, observed: int, recorded: int, value: str, minutes: int | None
    ) -> DecisionFollowUpRecord:
        return DecisionFollowUpRecord(
            follow_up_id=f"fup_{number}",
            decision_id=decision.decision_id,
            observed_at=DECIDED_AT + observed * DAY,
            observation_period=None,
            realized_result="Bills.",
            realized_value_eur=Decimal(value),
            realized_value_status="observed",
            evidence_effect="confirmed_decision",
            notes=None,
            actor=OPERATOR,
            created_at=DECIDED_AT + recorded * DAY,
            attention_minutes=minutes,
        )

    def event(number: int, kind: str, day: int, details: dict[str, Any]) -> DecisionLifecycleEvent:
        moment = DECIDED_AT + day * DAY
        return DecisionLifecycleEvent(
            f"dle_{number}", decision.decision_id, kind, f"k{number}", "x", "Reason.",
            json.dumps(details), OPERATOR, moment, moment,
        )

    late = follow_up(1, 50, 70, "5", 20)
    follow_ups = [late, follow_up(2, 65, 65, "-7", None)]
    events = [
        event(1, "evidence_superseded", 60, {"superseding_row_ref": "b2"}),
        event(2, "stopped", 80, {}),
    ]
    revisions = build_outcome_references(decision, follow_ups, events)
    assert [item["event_id"] for item in revisions[:5]] == RELEASED_EVENT_IDS
    # The newest exported value was the one recorded first; a correction follows.
    assert [item["cost"]["realized_value_eur"] for item in revisions[-2:]] == ["-7", "5"]
    assert revisions[-1]["supersedes"] == RELEASED_EVENT_IDS[-1]

    # What is recorded after the upgrade leaves all of that in place.
    newer = replace(late, follow_up_id="fup_0", recorded_seq=1)
    extended = build_outcome_references(decision, [*follow_ups, newer], events)
    assert extended[: len(revisions)] == revisions
    assert len(extended) == len(revisions) + 1


def test_existing_database_gains_the_column_without_numbering_old_rows(tmp_path: Path) -> None:
    store = ledger(str(tmp_path))
    decision = _decide(store, SubjectTable(battery_row()))
    _follow_up(store, decision, observed=50, recorded=51, value="5")
    with closing(sqlite3.connect(tmp_path / "config.db")) as connection:
        for table in ("decision_follow_ups", "decision_lifecycle_events"):
            connection.execute(f"ALTER TABLE {table} DROP COLUMN recorded_seq")
        connection.commit()
    store = ledger(str(tmp_path))
    _follow_up(store, decision, observed=40, recorded=52, value="6")
    assert [
        (str(item.realized_value_eur), item.recorded_seq)
        for item in store.list_decision_follow_ups(decision.decision_id)
    ] == [("5", None), ("6", 1)]
