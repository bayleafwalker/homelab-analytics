"""HLA-K04: a retry is one logical event; a correction supersedes and stays readable."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from apps.api.app import create_app
from packages.application.use_cases.decision_ledger import (
    DecisionRequest,
    DecisionStateConflictError,
    DecisionValidationError,
    FollowUpRequest,
    load_serialized_decision,
    record_decision,
    submit_follow_up,
)
from packages.application.use_cases.decision_outcome_reference import latest_outcome_reference
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.storage.run_metadata import RunMetadataRepository
from tests.decision_lifecycle_support import (
    DECIDED_AT,
    OPERATOR,
    SubjectTable,
    battery_row,
    definition_lookup,
    ledger,
)


class Reviewed:
    """One decision and its follow-ups."""

    def __init__(self, root: Path) -> None:
        self.store = ledger(str(root))
        self.decision_id = record_decision(
            self.store,
            definition_lookup=definition_lookup,
            subject_reader=SubjectTable(battery_row()).read,
            request=DecisionRequest(
                decision_key="kotiakku_battery_plan_review",
                subject_period="2026-01",
                outcome="keep_current_plan",
                rationale="Keep.",
            ),
            actor=OPERATOR,
            now=DECIDED_AT,
        ).decision_id

    def add(self, *, observed: int = 1, entered: int = 1, **request: Any) -> tuple[Any, bool]:
        return submit_follow_up(
            self.store,
            decision_id=self.decision_id,
            request=FollowUpRequest(
                observed_at=DECIDED_AT + timedelta(days=observed),
                realized_result="Bills reviewed.",
                evidence_effect="confirmed_decision",
                realized_value_status=(
                    "observed" if request.get("realized_value_eur") is not None else None
                ),
                **request,
            ),
            actor=OPERATOR,
            now=DECIDED_AT + timedelta(days=entered),
        )

    @property
    def revisions(self) -> list[dict[str, Any]]:
        return latest_outcome_reference(self.store, self.decision_id)[1]

    @property
    def attention(self) -> dict[str, Any]:
        return dict(self.revisions[-1]["attention"])

    def view(self) -> dict[str, Any]:
        return load_serialized_decision(
            self.store,
            self.store.get_decision_record(self.decision_id),
            today=DECIDED_AT.date(),
        )


@pytest.fixture
def reviewed(tmp_path: Path) -> Reviewed:
    return Reviewed(tmp_path)


def test_retried_follow_up_is_one_event_and_counts_its_minutes_once(reviewed: Reviewed) -> None:
    first, created = reviewed.add(attention_minutes=20, realized_value_eur=Decimal("5"))
    assert created
    exported = reviewed.revisions
    again, created = reviewed.add(
        attention_minutes=20, realized_value_eur=Decimal("5.00"), entered=2
    )
    assert not created and again == first
    assert reviewed.revisions == exported
    assert reviewed.attention["measured_minutes"] == 20
    # Another review is not a retry.
    _, created = reviewed.add(attention_minutes=20, observed=3, entered=3)
    assert created and reviewed.attention["measured_minutes"] == 40


def test_correction_supersedes_and_leaves_both_readable(reviewed: Reviewed) -> None:
    first, _ = reviewed.add(attention_minutes=20, realized_value_eur=Decimal("5"))
    exported = reviewed.revisions
    fix, created = reviewed.add(
        realized_value_eur=Decimal("-7"), corrects_follow_up_id=first.follow_up_id, entered=2
    )
    assert created
    assert reviewed.revisions[:2] == exported
    newest = reviewed.revisions[-1]
    assert newest["supersedes"] == exported[-1]["event_id"]
    assert newest["cost"]["realized_value_eur"] == "-7"
    assert newest["result"] == "rejected"
    assert newest["evidence_pointer"]["follow_up_corrections"] == [
        {"follow_up_id": fix.follow_up_id, "corrects": first.follow_up_id}
    ]
    # Unstated minutes keep the earlier figure; a stated one replaces it.
    assert reviewed.attention == {
        "measured_minutes": 20, "capture_coverage": "captured", "unknown_is_zero": False,
    }
    reviewed.add(attention_minutes=25, corrects_follow_up_id=fix.follow_up_id, entered=3)
    assert reviewed.attention["measured_minutes"] == 25
    shown = reviewed.view()["follow_ups"]
    assert [item["realized_value_eur"] for item in shown] == ["5", "-7", None]
    assert shown[0]["corrected_by"] == fix.follow_up_id
    assert shown[1]["corrects_follow_up_id"] == first.follow_up_id


def test_correcting_an_older_review_leaves_the_newest_result(reviewed: Reviewed) -> None:
    older, _ = reviewed.add(realized_value_eur=Decimal("5"))
    reviewed.add(realized_value_eur=Decimal("9"), observed=40, entered=40)
    due = reviewed.view()["lifecycle"]["next_review_due_on"]
    reviewed.add(
        realized_value_eur=Decimal("6"), corrects_follow_up_id=older.follow_up_id, entered=41
    )
    assert reviewed.revisions[-1]["cost"]["realized_value_eur"] == "9"
    assert reviewed.view()["lifecycle"]["next_review_due_on"] == due
    # Nobody entered minutes: two reviews, none known, not zero.
    assert reviewed.attention["measured_minutes"] is None
    assert reviewed.attention["capture_coverage"] == "not_captured"


def test_a_follow_up_has_one_correction_of_its_own_decision(reviewed: Reviewed) -> None:
    first, _ = reviewed.add()
    fix = {"corrects_follow_up_id": first.follow_up_id, "notes": "Typo."}
    reviewed.add(**fix, entered=2)
    assert reviewed.add(**fix, entered=3)[1] is False
    with pytest.raises(DecisionStateConflictError):
        reviewed.add(corrects_follow_up_id=first.follow_up_id, notes="Other.", entered=3)
    with pytest.raises(DecisionValidationError):
        reviewed.add(corrects_follow_up_id="fup_elsewhere", entered=3)


def test_api_answers_a_retry_with_the_stored_follow_up(tmp_path: Path) -> None:
    reviewed = Reviewed(tmp_path)
    client = TestClient(
        create_app(
            AccountTransactionService(
                landing_root=tmp_path / "landing",
                metadata_repository=RunMetadataRepository(tmp_path / "runs.db"),
            ),
            config_repository=reviewed.store,
            enable_unsafe_admin=True,
        )
    )
    url = f"/control/decisions/{reviewed.decision_id}/follow-ups"
    body = {
        "observed_at": (DECIDED_AT + timedelta(days=1)).isoformat(),
        "realized_result": "Bills reviewed.",
        "evidence_effect": "confirmed_decision",
        "attention_minutes": 20,
    }
    first, retry = client.post(url, json=body), client.post(url, json=body)
    assert (first.status_code, retry.status_code) == (201, 200)
    assert first.json() == retry.json()
    fix = {**body, "corrects_follow_up_id": first.json()["follow_up"]["follow_up_id"]}
    assert client.post(url, json=fix).status_code == 201
    assert client.post(url, json={**fix, "notes": "Again."}).status_code == 409
    assert reviewed.attention["measured_minutes"] == 20
