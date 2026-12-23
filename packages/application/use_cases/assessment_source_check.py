"""What readers are told when a month's source could not be read lately.

One wording for the API, the battery-plan page and the outcome feed.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from packages.domains.utilities.pipelines.battery_plan_reconcile import (
    SOURCE_NOT_CURRENT_REASONS,
)
from packages.storage.assessment_outcomes import AssessmentOutcomeStore, AssessmentSourceCheck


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


def list_source_checks(
    store: object, *, assessment_key: str, month: str | None = None
) -> list[AssessmentSourceCheckView]:
    if not isinstance(store, AssessmentOutcomeStore):
        return []
    return [
        _view(check)
        for check in store.list_assessment_source_checks(assessment_key=assessment_key)
        if month is None or check.period == month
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
