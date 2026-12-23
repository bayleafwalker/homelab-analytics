"""Append-only revision log of published assessments (HLA-K04).

An assessment is not a decision: nothing here references the decision ledger,
and no row says that anyone decided anything. The reporting marts an
assessment is published to are rebuilt in place, so they only hold the newest
result; this log keeps each distinct published result, in order, so a
correction can name the event it supersedes. Rows are never updated.

Source checks are separate and mutable: for a month whose source could not be
read at the latest unattended check they say whether the published result was
kept or the first result is still waited for, and since when. They describe the
source now, not the result, so they are never part of an event. One more row,
with ``ASSESSMENTS_STOPPED_PERIOD`` as its period, says that no month is
assessed at all, because the profile cannot be used.
"""

from __future__ import annotations

from collections.abc import Sequence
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


ASSESSMENTS_STOPPED_PERIOD = "*"


@dataclass(frozen=True)
class AssessmentSourceCheck:
    assessment_key: str
    period: str
    state: str  # kept | waiting; or, for all months, profile_invalid | profile_unconfigured
    reason_codes: tuple[str, ...]
    since: datetime  # first check in this state
    assessed_at: str | None  # of the kept result; None while waiting
    source_last_period_end: str | None  # newest data the source has reported
    checked_at: datetime


ASSESSMENT_SOURCE_CHECK_COLUMNS = (
    "assessment_key, period, state, reason_codes, since, assessed_at, "
    "source_last_period_end, checked_at"
)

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

    def replace_assessment_source_checks(
        self, assessment_key: str, checks: Sequence[AssessmentSourceCheck]
    ) -> None:
        """Make ``checks`` the only ones held for the key."""
        ...

    def list_assessment_source_checks(
        self, *, assessment_key: str | None = None
    ) -> list[AssessmentSourceCheck]:
        """All checks ordered by assessment key and period."""
        ...
