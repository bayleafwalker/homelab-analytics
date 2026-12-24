"""Unattended evidence trace for decisions whose evidence has no publisher here.

Battery-plan decisions are traced when their marts are published
(``battery_plan_assessment.py``). An electricity contract, its price and its
usage arrive through ordinary promotions, in the API as well as in the worker,
so nothing told the household that they were corrected after the decision. This
step looks at the current rows at the dispatch loop's idle yield point. It
reads on a short read-only handle, and opens none while no such decision is
recorded. A failure is logged and retried later; it never leaves the loop.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from apps.worker.battery_plan_assessment import RETRY_SECONDS
from packages.domains.utilities.battery_plan_decision import BATTERY_PLAN_DECISION_KEY
from packages.pipelines.household_decisions import DECISION_DEFINITIONS
from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.warehouse_session import build_read_only_aware_service_factory
from packages.shared.settings import AppSettings
from packages.storage.control_plane import ControlPlaneStore
from packages.storage.decision_ledger import DecisionLedgerStore
from packages.storage.duckdb_store import DuckDBStore

TRACED_KEYS = tuple(key for key in DECISION_DEFINITIONS if key != BATTERY_PLAN_DECISION_KEY)


class DecisionEvidenceTraceRunner:
    """Trace when due; the interval is that of the battery-plan assessment."""

    def __init__(
        self, settings: AppSettings, *, control_plane: ControlPlaneStore, logger: logging.Logger
    ) -> None:
        self._settings = settings
        self._control_plane = control_plane
        self._logger = logger
        self._next_due: datetime | None = None

    def maybe_run(self, *, now: datetime | None = None) -> dict[str, Any] | None:
        interval = self._settings.assessment_interval_seconds
        moment = now or datetime.now(UTC)
        if interval <= 0 or (self._next_due is not None and moment < self._next_due):
            return None
        self._next_due = moment + timedelta(seconds=interval)
        try:
            return self._run()
        except Exception as exc:
            self._next_due = moment + timedelta(seconds=min(interval, RETRY_SECONDS))
            self._logger.exception("decision evidence trace failed")
            return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}

    def _run(self) -> dict[str, Any] | None:
        # Imported here: the command handlers import the loop, which imports this module.
        from apps.worker.command_handlers.decision_commands import trace_decision_evidence

        ledger = self._control_plane
        if not isinstance(ledger, DecisionLedgerStore):
            return None
        keys = [key for key in TRACED_KEYS if ledger.list_decision_records(decision_key=key)]
        warehouse = self._settings.resolved_analytics_database_path
        if not keys or not warehouse.exists():
            return None
        store = DuckDBStore.open(str(warehouse), read_only=True)
        try:
            reporting = ReportingService(
                build_read_only_aware_service_factory()(store, True),
                access_mode=ReportingAccessMode.WAREHOUSE,
            )
            traces = {
                key: trace_decision_evidence(ledger, reporting, decision_key=key) for key in keys
            }
        finally:
            store.close()
        return {
            "status": "traced",
            "counts": {key: trace["counts"] for key, trace in traces.items() if trace},
        }
