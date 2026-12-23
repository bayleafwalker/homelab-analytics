"""Append-only revision log of published assessments (HLA-K04).

An assessment is not a decision: nothing here references the decision ledger,
and no row says that anyone decided anything. The reporting marts an
assessment is published to are rebuilt in place, so they only hold the newest
result; this log keeps each distinct published result, in order, so a
correction can name the event it supersedes. Rows are never updated.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class AssessmentOutcomeRevision:
    event_id: str
    assessment_key: str
    period: str
    revision: int
    supersedes: str | None
    content_fingerprint: str
    envelope: str  # JSON, exported as stored
    recorded_at: datetime


ASSESSMENT_OUTCOME_COLUMNS = (
    "event_id, assessment_key, period, revision, supersedes, "
    "content_fingerprint, envelope, recorded_at"
)


@runtime_checkable
class AssessmentOutcomeStore(Protocol):
    def append_assessment_outcome_revision(self, revision: AssessmentOutcomeRevision) -> bool:
        """Append a revision; ``False`` when that revision or event already exists."""
        ...

    def list_assessment_outcome_revisions(
        self, *, assessment_key: str | None = None
    ) -> list[AssessmentOutcomeRevision]:
        """All revisions ordered by assessment key, period and revision."""
        ...
