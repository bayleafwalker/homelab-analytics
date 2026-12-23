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

A failure is logged and retried later; it never leaves the loop.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

from packages.application.use_cases.assessment_outcome_reference import (
    pending_assessment_revisions,
    record_assessment_outcomes,
)
from packages.domains.utilities.battery_plan_decision import BATTERY_PLAN_DECISION_KEY
from packages.domains.utilities.pipelines.battery_plan_models import (
    MART_BATTERY_PLAN_OUTCOME_TABLE,
    MART_BATTERY_PLAN_OUTCOME_VALUES_TABLE,
)
from packages.domains.utilities.pipelines.battery_plan_outcome import (
    BatteryPlanEvidenceProfile,
    BatteryPlanOutcomeRows,
    BatteryPlanProfileResolution,
    assess_battery_plan_outcome,
    load_battery_plan_profile,
    read_battery_plan_inputs,
)
from packages.domains.utilities.pipelines.battery_plan_reconcile import (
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
from packages.storage.assessment_outcomes import AssessmentOutcomeStore
from packages.storage.control_plane import ControlPlaneStore
from packages.storage.duckdb_store import DuckDBStore

# After a failure, or while a month waits for its source, look again no sooner
# than this (or the interval, if shorter).
RETRY_SECONDS = 900
# A source that stays unreadable this long is itself the finding: months not
# published yet are then published as insufficient evidence.
MAX_SOURCE_WAIT = timedelta(hours=24)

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
    finish, and the next unattended run publishes again.
    """
    # Imported here: the command handlers import this module.
    from apps.worker.command_handlers.decision_commands import trace_decision_evidence

    result = publish_battery_plan_outcome(
        transformation_service,
        reporting_service,
        control_plane=control_plane,
        assessed=assessed,
    )
    trace = trace_decision_evidence(
        control_plane, reporting_service, decision_key=BATTERY_PLAN_DECISION_KEY
    )
    return {
        "refreshed": result.refreshed,
        "published": result.published,
        "lineage_run_ids": result.lineage_run_ids,
        "outcomes": result.outcomes,
        "decision_evidence_trace": trace,
        "assessment_events": record_assessment_outcomes(
            control_plane,
            read_warehouse_mart(transformation_service, MART_BATTERY_PLAN_OUTCOME_TABLE),
            read_warehouse_mart(transformation_service, MART_BATTERY_PLAN_OUTCOME_VALUES_TABLE),
        ),
    }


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
        # Kept in memory: a restart only causes one more check, and a check
        # that finds nothing changed writes nothing.
        self._next_due: datetime | None = None
        self._source_not_current_since: datetime | None = None

    def maybe_run(self, *, now: datetime | None = None) -> dict[str, Any] | None:
        interval = self._settings.assessment_interval_seconds
        moment = now or datetime.now(UTC)
        if interval <= 0 or (self._next_due is not None and moment < self._next_due):
            return None
        retry = timedelta(seconds=min(interval, RETRY_SECONDS))
        self._next_due = moment + timedelta(seconds=interval)
        try:
            resolution = self._profile_loader()
            if resolution.status == "unconfigured":
                return None
            if resolution.profile is None:
                self._logger.warning("battery-plan profile is invalid; nothing assessed")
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

        plan = reconcile_battery_plan_outcome(
            inputs.published,
            assess_battery_plan_outcome(inputs, resolution=resolution, assessed_at=now),
            assessed_at=now,
            timezone=_timezone(profile),
            wait_for_source=(
                self._source_not_current_since is None
                or now - self._source_not_current_since < MAX_SOURCE_WAIT
            ),
        )
        if not plan.source_not_current:
            self._source_not_current_since = None
        elif self._source_not_current_since is None:
            self._source_not_current_since = now

        result: dict[str, Any] = {
            "status": "unchanged",
            "changed_months": list(plan.changed_months),
            "retained_months": list(plan.retained_months),
            "waiting_months": list(plan.waiting_months),
            "source_current": not plan.source_not_current,
        }
        if plan.needs_write or self._unrecorded(plan.rows, now):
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
        return result

    def _unrecorded(self, rows: BatteryPlanOutcomeRows, now: datetime) -> bool:
        return isinstance(self._control_plane, AssessmentOutcomeStore) and bool(
            pending_assessment_revisions(
                self._control_plane, rows.summaries, rows.values, recorded_at=now
            )
        )


def _timezone(profile: BatteryPlanEvidenceProfile) -> tzinfo:
    try:
        return ZoneInfo(profile.household_timezone)
    except (LookupError, ValueError):
        return UTC
