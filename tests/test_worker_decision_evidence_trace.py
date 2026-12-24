"""HLA-K02: a corrected contract is noticed without anyone asking for a trace."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from apps.worker.battery_plan_assessment import RETRY_SECONDS
from apps.worker.decision_evidence_trace import DecisionEvidenceTraceRunner
from packages.application.use_cases.decision_ledger import (
    DecisionRequest,
    list_commitment_reviews,
    record_decision,
)
from packages.pipelines.household_decisions import get_decision_definition, read_decision_subject
from packages.storage.duckdb_store import DuckDBStore
from tests.decision_lifecycle_support import OPERATOR
from tests.test_battery_plan_assessment import Household
from tests.test_energy_contract_decision import KEY, _prices, _usage

NOW = datetime(2026, 2, 1, 12, tzinfo=UTC)


def _land(
    household: Household, prices: list[dict[str, Any]], usage: list[dict[str, Any]]
) -> None:
    """What a promotion leaves in the marts, in whichever process it ran."""
    transformation, _ = household.services(NOW)
    store = transformation.store
    for table, rows in (
        ("mart_electricity_price_current", prices),
        (
            "mart_utility_cost_trend_monthly",
            [{**row, "currency": "EUR", "meter_count": 1} for row in usage],
        ),
    ):
        store.execute(f"DELETE FROM {table}")
        columns = {row[0] for row in store.fetchall(f"DESCRIBE {table}")}
        store.insert_rows(table, [{k: v for k, v in row.items() if k in columns} for row in rows])
    store.close()


def _decide(household: Household) -> None:
    transformation, reporting = household.services(NOW)
    record_decision(
        household.control_plane,
        definition_lookup=get_decision_definition,
        subject_reader=lambda key, period: read_decision_subject(key, reporting, period),
        request=DecisionRequest(
            decision_key=KEY, subject_period="current", outcome="keep_current_contract",
            rationale="Good enough.",
        ),
        actor=OPERATOR,
        now=NOW,
    )
    transformation.store.close()


def _runner(household: Household) -> DecisionEvidenceTraceRunner:
    return DecisionEvidenceTraceRunner(
        household.settings,
        control_plane=household.control_plane,
        logger=logging.getLogger("test"),
    )


def test_corrected_contract_price_asks_for_a_review_by_itself(tmp_path: Path) -> None:
    household = Household(tmp_path)
    _land(household, _prices(), _usage(12))
    _decide(household)
    runner = _runner(household)
    assert runner.maybe_run(now=NOW) == {"status": "traced", "counts": {KEY: {"unchanged": 1}}}

    # The next bill is no correction.
    _land(household, _prices(), _usage(13))
    assert runner.maybe_run(now=NOW + timedelta(hours=1)) is None
    later = NOW + timedelta(hours=7)
    assert runner.maybe_run(now=later) == {"status": "traced", "counts": {KEY: {"unchanged": 1}}}

    corrected = _prices()
    corrected[0]["unit_price"] = "0.0990"
    _land(household, corrected, _usage(13))
    result = runner.maybe_run(now=later + timedelta(hours=7))
    assert result == {"status": "traced", "counts": {KEY: {"superseded": 1}}}
    [review] = list_commitment_reviews(household.control_plane, today=NOW.date())
    assert review["state"] == "review_required"
    # The handle is closed again: another writer gets the file.
    DuckDBStore.open(str(household.path)).close()


def test_nothing_is_opened_without_a_decision_and_a_failure_is_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    household = Household(tmp_path)
    _land(household, _prices(), _usage(12))
    opened: list[bool] = []
    original = DuckDBStore.open

    def open_store(path: str, *, read_only: bool = False) -> DuckDBStore:
        opened.append(read_only)
        if fail:
            raise OSError("locked")
        return original(path, read_only=read_only)

    fail = True
    idle = _runner(household)
    with monkeypatch.context() as patched:
        patched.setattr(DuckDBStore, "open", staticmethod(open_store))
        assert idle.maybe_run(now=NOW) is None
    assert opened == []

    _decide(household)
    runner = _runner(household)
    with monkeypatch.context() as patched:
        patched.setattr(DuckDBStore, "open", staticmethod(open_store))
        failed = runner.maybe_run(now=NOW)
        assert failed is not None and failed["status"] == "failed"
        fail = False
        retried = runner.maybe_run(now=NOW + timedelta(seconds=RETRY_SECONDS))
        assert retried is not None and retried["status"] == "traced"
    assert opened == [True, True]
