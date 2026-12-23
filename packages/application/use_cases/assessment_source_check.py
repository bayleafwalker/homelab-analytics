"""What readers are told when results are older than they look.

Either a month's source could not be read lately, or the profile cannot be used
and nothing is assessed at all. One wording for the API, the battery-plan page and the outcome feed.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from packages.domains.utilities.pipelines.battery_plan_reconcile import (
    SOURCE_NOT_CURRENT_REASONS,
)
from packages.storage.assessment_outcomes import (
    ASSESSMENTS_STOPPED_PERIOD,
    AssessmentOutcomeStore,
    AssessmentSourceCheck,
)


class AssessmentSourceCheckView(BaseModel):
    month: str
    state: str  # kept | waiting
    message: str
    kept_from_assessed_at: str | None
    # End of the newest data the source reported or, when that is unknown, the
    # first check that found it unreadable. Null when the source is current.
    source_not_current_since: str | None
    first_seen_at: str
    checked_at: str
    reason_codes: list[str]


class AssessmentsStoppedView(BaseModel):
    reason: str  # profile_invalid | profile_unconfigured
    message: str
    since: str  # first check that found it
    checked_at: str


_STOPPED_CAUSES = {
    "profile_invalid": "The battery-plan profile is missing, unreadable or malformed",
    "profile_unconfigured": "No battery-plan profile is configured",
}


def record_profile_status(
    store: object, *, assessment_key: str, status: str, now: datetime
) -> None:
    """Note that assessments have stopped, or clear the note once they can run."""
    if not isinstance(store, AssessmentOutcomeStore):
        return
    checks = store.list_assessment_source_checks(assessment_key=assessment_key)
    months = [check for check in checks if check.period != ASSESSMENTS_STOPPED_PERIOD]
    if status == "configured":
        if months != checks:
            store.replace_assessment_source_checks(assessment_key, months)
        return
    state = f"profile_{status}"
    since = next(
        (
            check.since
            for check in checks
            if check.period == ASSESSMENTS_STOPPED_PERIOD and check.state == state
        ),
        now,
    )
    stopped = AssessmentSourceCheck(
        assessment_key=assessment_key,
        period=ASSESSMENTS_STOPPED_PERIOD,
        state=state,
        reason_codes=(),
        since=since,
        assessed_at=None,
        source_last_period_end=None,
        checked_at=now,
    )
    store.replace_assessment_source_checks(assessment_key, [*months, stopped])


def assessments_stopped(
    store: object, *, assessment_key: str, has_results: bool
) -> AssessmentsStoppedView | None:
    if not isinstance(store, AssessmentOutcomeStore):
        return None
    for check in store.list_assessment_source_checks(assessment_key=assessment_key):
        if check.period != ASSESSMENTS_STOPPED_PERIOD:
            continue
        # Never set up is not a fault; set up once and then removed is news.
        if check.state == "profile_unconfigured" and not has_results:
            return None
        since = _when(check.since)
        return AssessmentsStoppedView(
            reason=check.state,
            message=(
                f"{_STOPPED_CAUSES[check.state]}, first seen {since}. Assessments have "
                "stopped; any results shown are from before."
            ),
            since=check.since.isoformat(),
            checked_at=check.checked_at.isoformat(),
        )
    return None


def list_source_checks(
    store: object, *, assessment_key: str, month: str | None = None
) -> list[AssessmentSourceCheckView]:
    if not isinstance(store, AssessmentOutcomeStore):
        return []
    return [
        _view(check)
        for check in store.list_assessment_source_checks(assessment_key=assessment_key)
        if check.period != ASSESSMENTS_STOPPED_PERIOD and month in (None, check.period)
    ]


def source_check_payload(check: AssessmentSourceCheck) -> dict[str, object]:
    return _view(check).model_dump()


def _view(check: AssessmentSourceCheck) -> AssessmentSourceCheckView:
    reasons = set(check.reason_codes)
    not_current_since = None
    if SOURCE_NOT_CURRENT_REASONS & reasons:
        not_current_since = check.source_last_period_end or check.since.isoformat()
        cause = f"The source has not been current since {_when(not_current_since)}."
    elif check.state == "waiting":
        cause = "The month has only just closed and the source may still be processing it."
    elif "monthly_window_counters_missing" in reasons:
        cause = f"The source no longer reports this month; first seen {_when(check.since)}."
    else:
        cause = f"The profile's entity mapping cannot be used; first seen {_when(check.since)}."
    status = (
        f"Kept from the assessment of {_when(check.assessed_at)}."
        if check.state == "kept" and check.assessed_at
        else "Not published yet."
    )
    return AssessmentSourceCheckView(
        month=check.period,
        state=check.state,
        message=f"{status} {cause}",
        kept_from_assessed_at=check.assessed_at,
        source_not_current_since=not_current_since,
        first_seen_at=check.since.isoformat(),
        checked_at=check.checked_at.isoformat(),
        reason_codes=list(check.reason_codes),
    )


def _when(value: str | datetime) -> str:
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return moment.strftime("%Y-%m-%d %H:%M UTC")
