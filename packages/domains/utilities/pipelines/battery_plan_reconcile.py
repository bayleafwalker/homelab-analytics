"""Decide which freshly assessed battery-plan months should replace published ones.

A manual refresh republishes whatever it assessed. An unattended one runs
again and again over the same closed months, so it must tell a changed result
from a re-run, and a changed result from a source it cannot read right now:

- **unchanged** months keep their published rows (and ``assessment_id``)
  verbatim, so decisions and references pinned to them are not disturbed;
- **absent evidence** (source stale, unavailable, wrongly mapped, or no longer
  holding the month) never overturns a published month: the evidence was not
  contradicted. The month is reported as kept, so readers can say so;
- a month **not published yet** waits while it has only just closed, or while
  the source has not been current for less than ``MAX_SOURCE_WAIT``, instead of
  being published as insufficient and corrected minutes later.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta, tzinfo
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from packages.domains.utilities.pipelines.battery_plan_disclosure import disclose_outcome
from packages.domains.utilities.pipelines.battery_plan_models import (
    MART_BATTERY_PLAN_OUTCOME_COLUMNS,
    MART_BATTERY_PLAN_OUTCOME_VALUES_COLUMNS,
)
from packages.domains.utilities.pipelines.battery_plan_outcome import (
    BatteryPlanOutcomeRows,
)

# How long after a month closes an insufficient first result is held back: the
# source needs time to process the last windows and prices.
MONTH_SETTLING_PERIOD = timedelta(hours=24)
# A source that stays unreadable this long is itself the finding: months not
# published yet are then published as insufficient evidence.
MAX_SOURCE_WAIT = timedelta(hours=24)

# The source cannot be read at the moment; another attempt may succeed.
SOURCE_NOT_CURRENT_REASONS = frozenset(
    {
        "source_history_table_missing",
        "source_snapshot_missing",
        "source_period_end_missing",
        "source_measurements_stale",
    }
)
# Also a mapping that reads no source, and a source that dropped the month.
_EVIDENCE_ABSENT_REASONS = SOURCE_NOT_CURRENT_REASONS | {
    "source_entity_mapping_incomplete",
    "source_entity_mapping_invalid",
    "source_entity_mapping_ambiguous",
    "monthly_window_counters_missing",
}

# Differ on every run without the result having changed.
_RUN_COLUMNS = frozenset(
    {
        "assessment_id",
        "assessed_at",
        "source_last_period_end",
        "freshness_age_minutes",
        "source_run_ids_json",
        "source_report_ingested_at",
    }
)
_RUN_VALUE_KEYS = frozenset({"freshness_age_minutes"})
_MART_SCALE = Decimal("0.0001")


@dataclass(frozen=True)
class HeldMonth:
    """A month whose latest assessment was not published, and why."""

    month: str
    reason_codes: tuple[str, ...]
    source_last_period_end: str | None
    kept_assessed_at: str | None  # None: nothing published yet

    @property
    def source_not_current(self) -> bool:
        return bool(SOURCE_NOT_CURRENT_REASONS & set(self.reason_codes))


@dataclass(frozen=True)
class BatteryPlanReconciliation:
    rows: BatteryPlanOutcomeRows
    changed_months: tuple[str, ...]  # new, changed or no longer selected
    retained_months: tuple[HeldMonth, ...]  # published result kept, evidence absent now
    waiting_months: tuple[HeldMonth, ...]  # not published yet, held back
    source_not_current: bool

    @property
    def needs_write(self) -> bool:
        return bool(self.changed_months)


def reconcile_battery_plan_outcome(
    published: BatteryPlanOutcomeRows,
    assessed: BatteryPlanOutcomeRows,
    *,
    assessed_at: datetime,
    timezone: tzinfo,
    not_current_since: Mapping[str, datetime] | None = None,
) -> BatteryPlanReconciliation:
    """``not_current_since`` holds when each waiting month was first held back."""
    since = not_current_since or {}
    if not assessed.summaries:
        # No closed month is selected, for example a start month in the future.
        return BatteryPlanReconciliation(published, (), (), (), False)
    current = _by_month(published)
    fresh = _by_month(assessed)
    result = BatteryPlanOutcomeRows()
    changed: list[str] = []
    retained: list[HeldMonth] = []
    waiting: list[HeldMonth] = []
    source_not_current = False
    for month, (summary, values) in fresh.items():
        insufficient = summary["verdict"] == "insufficient_evidence"
        reasons = set(json.loads(str(summary["reason_codes_json"])))
        not_current = bool(SOURCE_NOT_CURRENT_REASONS & reasons)
        source_not_current = source_not_current or not_current
        held = HeldMonth(
            month=month,
            reason_codes=tuple(sorted(reasons)),
            source_last_period_end=summary["source_last_period_end"],
            kept_assessed_at=None,
        )
        existing = current.get(month)
        # A row published without a profile never read any evidence.
        if existing is not None and existing[0]["profile_status"] != "configured":
            existing = None
        if existing is not None:
            # Rows of an earlier release may state what is withheld today; a
            # kept month is corrected in that respect only.
            stored, existing = existing, disclose_outcome(*existing)
            corrected = _material(*stored) != _material(*existing)
            if _material(*existing) == _material(summary, values):
                if corrected:
                    changed.append(month)
                summary, values = existing
            elif insufficient and _EVIDENCE_ABSENT_REASONS & reasons:
                retained.append(replace(held, kept_assessed_at=existing[0]["assessed_at"]))
                if corrected:
                    changed.append(month)
                summary, values = existing
            else:
                changed.append(month)
        elif insufficient and (
            (not_current and assessed_at - since.get(month, assessed_at) < MAX_SOURCE_WAIT)
            or _just_closed(month, assessed_at=assessed_at, timezone=timezone)
        ):
            waiting.append(held)
            continue
        else:
            changed.append(month)
        result.summaries.append(summary)
        result.values.extend(values)
    # Months the profile no longer selects leave the marts.
    changed.extend(month for month in current if month not in fresh)
    return BatteryPlanReconciliation(
        rows=result,
        changed_months=tuple(sorted(changed)),
        retained_months=tuple(retained),
        waiting_months=tuple(waiting),
        source_not_current=source_not_current,
    )


def _by_month(
    rows: BatteryPlanOutcomeRows,
) -> dict[str, tuple[dict[str, Any], list[dict[str, Any]]]]:
    return {
        str(summary["decision_month"]): (
            summary,
            [
                value
                for value in rows.values
                if value["assessment_id"] == summary["assessment_id"]
            ],
        )
        for summary in rows.summaries
    }


def _material(summary: Mapping[str, Any], values: list[dict[str, Any]]) -> tuple[Any, ...]:
    return (
        tuple(
            _comparable(summary.get(name))
            for name, _ in MART_BATTERY_PLAN_OUTCOME_COLUMNS
            if name not in _RUN_COLUMNS
        ),
        tuple(
            tuple(
                _comparable(value.get(name))
                for name, _ in MART_BATTERY_PLAN_OUTCOME_VALUES_COLUMNS
                if name not in _RUN_COLUMNS
            )
            for value in sorted(values, key=lambda item: int(item["display_order"]))
            if value["value_key"] not in _RUN_VALUE_KEYS
        ),
    )


def _comparable(value: Any) -> Any:
    """Compare a computed number with the same number read back from the mart."""
    if isinstance(value, bool) or not isinstance(value, int | float | Decimal):
        return value
    return str(Decimal(str(value)).quantize(_MART_SCALE, rounding=ROUND_HALF_UP))


def _just_closed(month: str, *, assessed_at: datetime, timezone: tzinfo) -> bool:
    try:
        start = datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone)
    except ValueError:
        return False
    end = start.replace(year=start.year + start.month // 12, month=start.month % 12 + 1)
    age = assessed_at.astimezone(UTC) - end.astimezone(UTC)
    return timedelta(0) <= age < MONTH_SETTLING_PERIOD
