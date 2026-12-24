"""Battery-plan assessment publishing, by command and unattended.

The unattended step runs *inside* the dispatch loop, at the same idle yield
point as the scheduled backup (``apps/worker/ops.py``). DuckDB admits one
read-write process per file, and the worker loop is the process that already
writes the marts; a CronJob would be one more writer competing for the lock
(and for the ReadWriteOnce volume). The step:

1. reads history and the published marts on a short read-only handle, so the
   API's writes are blocked only while rows are read;
2. assesses with no handle open;
3. opens the warehouse for writing only when a result changed or an earlier
   run did not finish, and closes it again.

Months whose source cannot be read are recorded as source checks in the control
plane, so readers see that a result was kept and a wait survives a restart. So is
a profile that cannot be used, because then nothing is assessed at all.

A failure is logged and retried later; it never leaves the loop.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from packages.application.use_cases.assessment_outcome_reference import (
    pending_assessment_revisions,
    record_assessment_outcomes,
)
from packages.application.use_cases.assessment_source_check import record_profile_status
from packages.domains.utilities.battery_plan_decision import BATTERY_PLAN_DECISION_KEY
from packages.domains.utilities.pipelines.battery_plan_models import (
    MART_BATTERY_PLAN_OUTCOME_TABLE,
    MART_BATTERY_PLAN_OUTCOME_VALUES_TABLE,
)
from packages.domains.utilities.pipelines.battery_plan_outcome import (
    BATTERY_PLAN_PROFILE_ENV,
    BatteryPlanEvidenceProfile,
    BatteryPlanOutcomeRows,
    BatteryPlanProfileResolution,
    assess_battery_plan_outcome,
    load_battery_plan_profile,
    read_battery_plan_inputs,
)
from packages.domains.utilities.pipelines.battery_plan_reconcile import (
    SOURCE_NOT_CURRENT_REASONS,
    HeldMonth,
    reconcile_battery_plan_outcome,
)
from packages.pipelines.battery_plan_outcome_publication import (
    publish_battery_plan_outcome,
)
from packages.pipelines.mart_read_registry import read_warehouse_mart
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.transformation_service import TransformationService
from packages.shared.metrics import MetricsRegistry, metrics_registry
from packages.shared.settings import AppSettings
from packages.storage.assessment_outcomes import AssessmentOutcomeStore, AssessmentSourceCheck
from packages.storage.control_plane import ControlPlaneStore
from packages.storage.duckdb_store import DuckDBStore

# After a failure, or while a month waits for its source, look again no sooner
# than this (or the interval, if shorter).
RETRY_SECONDS = 900

ServiceBuilder = Callable[[], tuple[TransformationService, ReportingService]]


def publish_and_record_battery_plan(
    transformation_service: TransformationService,
    reporting_service: ReportingService,
    control_plane: ControlPlaneStore,
    *,
    assessed: BatteryPlanOutcomeRows | None = None,
) -> dict[str, Any]:
    """Publish, trace corrected decisions, then log changed results.

    The log comes last: a result missing from it marks a run that did not
    finish, and the next unattended run publishes again. What the marts hold is
    logged before it is overwritten, so a result is not lost when the source
    changes between the unfinished run and the next one.
    """
    # Imported here: the command handlers import this module.
    from apps.worker.command_handlers.decision_commands import trace_decision_evidence

    resolution = transformation_service.battery_plan_profile_loader()
    profile_status = resolution.status
    if assessed is None:
        record_profile_status(
            control_plane,
            assessment_key=BATTERY_PLAN_DECISION_KEY,
            status=profile_status,
            now=transformation_service.clock(),
        )
    replaced = read_warehouse_mart(transformation_service, MART_BATTERY_PLAN_OUTCOME_TABLE)
    earlier_events = _record_published(transformation_service, control_plane)
    result = publish_battery_plan_outcome(
        transformation_service,
        reporting_service,
        control_plane=control_plane,
        assessed=assessed,
    )
    trace = trace_decision_evidence(
        control_plane, reporting_service, decision_key=BATTERY_PLAN_DECISION_KEY
    )
    events = [
        *earlier_events,
        *_record_published(
            transformation_service,
            control_plane,
            replaced=replaced,
            excludes=resolution.excludes,
        ),
    ]
    if assessed is None:
        _drop_answered_checks(control_plane, result.outcomes)
    return {
        "profile_status": profile_status,
        "refreshed": result.refreshed,
        "published": result.published,
        "lineage_run_ids": result.lineage_run_ids,
        "outcomes": result.outcomes,
        "decision_evidence_trace": trace,
        "assessment_events": events,
    }


def _record_published(
    transformation_service: TransformationService,
    control_plane: ControlPlaneStore,
    *,
    replaced: Sequence[Mapping[str, Any]] = (),
    excludes: Callable[[str], bool] | None = None,
) -> list[str]:
    return record_assessment_outcomes(
        control_plane,
        read_warehouse_mart(transformation_service, MART_BATTERY_PLAN_OUTCOME_TABLE),
        read_warehouse_mart(transformation_service, MART_BATTERY_PLAN_OUTCOME_VALUES_TABLE),
        replaced=replaced,
        excludes=excludes,
    )


def _drop_answered_checks(
    control_plane: ControlPlaneStore, outcomes: list[dict[str, object]]
) -> None:
    """A manual refresh publishes what it finds; only untouched rows stay kept."""
    if not isinstance(control_plane, AssessmentOutcomeStore):
        return
    assessed_at = {row["decision_month"]: row["assessed_at"] for row in outcomes}
    checks = control_plane.list_assessment_source_checks(assessment_key=BATTERY_PLAN_DECISION_KEY)
    remaining = [
        check for check in checks if assessed_at.get(check.period) == check.assessed_at
    ]
    if remaining != checks:
        control_plane.replace_assessment_source_checks(BATTERY_PLAN_DECISION_KEY, remaining)


class BatteryPlanAssessmentRunner:
    """Assess closed months at the loop's idle yield point when due."""

    def __init__(
        self,
        settings: AppSettings,
        *,
        build_services: ServiceBuilder,
        control_plane: ControlPlaneStore,
        logger: logging.Logger,
        registry: MetricsRegistry = metrics_registry,
        profile_loader: Callable[[], BatteryPlanProfileResolution] = load_battery_plan_profile,
    ) -> None:
        self._settings = settings
        self._build_services = build_services
        self._control_plane = control_plane
        self._logger = logger
        self._registry = registry
        self._profile_loader = profile_loader
        # Kept in memory: a restart only causes one more check. How long a month
        # has waited is stored, so restarts cannot postpone it for ever.
        self._next_due: datetime | None = None
        self._profile_status: str | None = None

    def maybe_run(self, *, now: datetime | None = None) -> dict[str, Any] | None:
        interval = self._settings.assessment_interval_seconds
        moment = now or datetime.now(UTC)
        if interval <= 0 or (self._next_due is not None and moment < self._next_due):
            return None
        retry = timedelta(seconds=min(interval, RETRY_SECONDS))
        self._next_due = moment + timedelta(seconds=interval)
        try:
            resolution = self._profile_loader()
            self._note_profile(resolution.status, moment)
            if resolution.status == "unconfigured":
                return None
            if resolution.profile is None:
                # Look again soon: the file can be corrected without a restart.
                self._next_due = moment + retry
                result: dict[str, Any] = {"status": "profile_invalid"}
            else:
                result = self._run(resolution, resolution.profile, moment)
                if result["waiting_months"] or not result["source_current"]:
                    self._next_due = moment + retry
        except Exception as exc:
            self._next_due = moment + retry
            self._logger.exception("battery-plan assessment failed")
            result = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
        self._registry.inc(
            "homelab_analytics_worker_assessments_total",
            1,
            help_text="Unattended battery-plan assessment runs by this worker, by outcome.",
            labels={"outcome": str(result["status"])},
        )
        return result

    def _note_profile(self, status: str, now: datetime) -> None:
        """Tell readers, and log once per change rather than once per check."""
        if status != self._profile_status:
            if status == "unconfigured":
                self._logger.info(
                    "%s is not set; battery-plan assessments are off", BATTERY_PLAN_PROFILE_ENV
                )
            elif status != "configured":
                self._logger.warning(
                    "battery-plan profile is missing, unreadable or malformed;"
                    " assessments have stopped (%s)",
                    BATTERY_PLAN_PROFILE_ENV,
                )
            elif self._profile_status is not None:
                self._logger.info("battery-plan profile is usable; assessments resume")
            self._profile_status = status
        record_profile_status(
            self._control_plane,
            assessment_key=BATTERY_PLAN_DECISION_KEY,
            status=status,
            now=now,
        )

    def _run(
        self,
        resolution: BatteryPlanProfileResolution,
        profile: BatteryPlanEvidenceProfile,
        now: datetime,
    ) -> dict[str, Any]:
        warehouse = self._settings.resolved_analytics_database_path
        if not warehouse.exists():
            return {"status": "no_warehouse", "waiting_months": [], "source_current": False}
        store = DuckDBStore.open(str(warehouse), read_only=True)
        try:
            inputs = read_battery_plan_inputs(store, resolution=resolution, assessed_at=now)
        finally:
            store.close()

        assessed = assess_battery_plan_outcome(inputs, resolution=resolution, assessed_at=now)
        if not assessed.summaries:
            return {"status": "no_closed_month", "waiting_months": [], "source_current": True}
        previous = self._source_checks()
        plan = reconcile_battery_plan_outcome(
            inputs.published,
            assessed,
            assessed_at=now,
            timezone=ZoneInfo(profile.household_timezone),
            not_current_since={
                month: check.since
                for month, check in previous.items()
                if check.state == "waiting"
                and SOURCE_NOT_CURRENT_REASONS & set(check.reason_codes)
            },
        )

        result: dict[str, Any] = {
            "status": "unchanged",
            "changed_months": list(plan.changed_months),
            "retained_months": [held.month for held in plan.retained_months],
            "waiting_months": [held.month for held in plan.waiting_months],
            "source_current": not plan.source_not_current,
        }
        if plan.needs_write or self._unrecorded(plan.rows, resolution, now):
            transformation_service, reporting_service = self._build_services()
            try:
                published = publish_and_record_battery_plan(
                    transformation_service,
                    reporting_service,
                    self._control_plane,
                    assessed=plan.rows,
                )
            finally:
                # Same rule as promotions: no handle open at the yield point.
                transformation_service.store.close()
            result["status"] = "published"
            result["assessment_events"] = published["assessment_events"]
        checks = [
            _source_check(held, state, previous.get(held.month), now)
            for state, months in (
                ("kept", plan.retained_months),
                ("waiting", plan.waiting_months),
            )
            for held in months
        ]
        if (checks or previous) and isinstance(self._control_plane, AssessmentOutcomeStore):
            self._control_plane.replace_assessment_source_checks(
                BATTERY_PLAN_DECISION_KEY, checks
            )
        return result

    def _source_checks(self) -> dict[str, AssessmentSourceCheck]:
        if not isinstance(self._control_plane, AssessmentOutcomeStore):
            return {}
        return {
            check.period: check
            for check in self._control_plane.list_assessment_source_checks(
                assessment_key=BATTERY_PLAN_DECISION_KEY
            )
        }

    def _unrecorded(
        self, rows: BatteryPlanOutcomeRows, resolution: BatteryPlanProfileResolution, now: datetime
    ) -> bool:
        return isinstance(self._control_plane, AssessmentOutcomeStore) and bool(
            pending_assessment_revisions(
                self._control_plane,
                rows.summaries,
                rows.values,
                recorded_at=now,
                excludes=resolution.excludes,
            )
        )


def _source_check(
    held: HeldMonth, state: str, previous: AssessmentSourceCheck | None, now: datetime
) -> AssessmentSourceCheck:
    # The same condition continues, unless the month was held for another cause.
    continues = (
        previous is not None
        and previous.state == state
        and bool(SOURCE_NOT_CURRENT_REASONS & set(previous.reason_codes))
        == held.source_not_current
    )
    return AssessmentSourceCheck(
        assessment_key=BATTERY_PLAN_DECISION_KEY,
        period=held.month,
        state=state,
        reason_codes=held.reason_codes,
        since=previous.since if previous is not None and continues else now,
        assessed_at=held.kept_assessed_at,
        source_last_period_end=held.source_last_period_end
        or (previous.source_last_period_end if previous is not None and continues else None),
        checked_at=now,
    )
