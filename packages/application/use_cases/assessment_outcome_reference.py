"""Outcome references for published battery-plan assessments (HLA-K04).

An assessment says what the evidence for a closed month showed. It is not a
decision: the envelope says so, references no ledger record, and is built from
the published mart rows alone. Measured values, estimates and the monthly
battery cost are separate sections; a value HLA does not have is ``null`` with
``is_missing``, never zero; an ``insufficient_evidence`` result states no
saving even when the source offered a figure. Freshness is that of the
assessment, not of today. HA entity ids, source rows and
run ids are not exported.

Identity and corrections: the marts are rebuilt in place, so an earlier result
is gone once they are refreshed. Every distinct published result is therefore
appended to ``assessment_outcome_revisions`` in the control plane. A re-run
with the same result appends nothing, so the feed repeats the same event; a
changed result appends the next revision, whose ``supersedes`` names the event
before it. ``recorded_from`` (which assessment run was recorded, and when) is
outside the ``event_id`` because it does not change what the result says.
Results replaced before the log existed were not kept, and
``history_coverage`` says that revisions are only known from then on.

Attention and review cost are declared unknown when the feed is built
(``decision_outcome_reference.py``), outside the stored envelope.

A source check (``assessment_source_check.py``) says that the source could not be read
lately, so a result was kept or is still awaited. It changes from check to
check, so it accompanies an event and never enters its content or ``event_id``.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from packages.application.use_cases.decision_outcome_reference import (
    EXCLUDED_CONTENT,
    EXPORT_OPERATION,
    REPO_ID,
)
from packages.domains.utilities.battery_plan_decision import (
    BATTERY_PLAN_OUTCOME_PUBLICATION_KEY,
)
from packages.domains.utilities.battery_plan_publications import (
    BATTERY_PLAN_OUTCOME_PUBLICATION,
)
from packages.domains.utilities.pipelines.battery_plan_disclosure import (
    coverage_is_known,
    disclose_outcome,
)
from packages.storage.assessment_outcomes import (
    AssessmentOutcomeRevision,
    AssessmentOutcomeStore,
)

ASSESSMENT_REFERENCE_SCHEMA = "hla-assessment-reference/v1"

_EFFECTIVE_COST_KEY = "effective_monthly_cost_eur"
_COST_INPUT_KEYS = (
    "battery_monthly_cost_eur",
    "battery_total_cost_eur",
    "akkureservihyvitys_monthly_eur",
)


def pending_assessment_revisions(
    store: AssessmentOutcomeStore,
    summaries: Sequence[Mapping[str, Any]],
    values: Sequence[Mapping[str, Any]],
    *,
    recorded_at: datetime,
) -> list[AssessmentOutcomeRevision]:
    """Revisions the published rows add to the log; empty when nothing changed."""
    latest = {
        (item.assessment_key, item.period): item
        for item in store.list_assessment_outcome_revisions()
    }
    pending = []
    for row in sorted(summaries, key=lambda item: str(item["decision_month"])):
        window = _observation_window(str(row["decision_month"]))
        # Without a usable profile nothing was assessed; the mart row only says
        # what to configure and must not supersede a real result.
        # An open month is not a result either; earlier releases published those.
        if (
            row["profile_status"] != "configured"
            or window is None
            or "decision_month_not_closed" in json.loads(str(row["reason_codes_json"]))
        ):
            continue
        # Rows of an earlier release must read like today's, or the same result
        # would look changed.
        row, row_values = disclose_outcome(
            row, [item for item in values if item["assessment_id"] == row["assessment_id"]]
        )
        previous = latest.get((str(row["decision_key"]), str(row["decision_month"])))
        content = _content(row, row_values, window)
        # Wording may be edited between releases without the result changing.
        fingerprint = _digest({k: v for k, v in content.items() if k != "limitations"})
        if previous is not None and previous.content_fingerprint == fingerprint:
            continue
        pending.append(_revision(row, content, fingerprint, previous, recorded_at))
    return pending


def record_assessment_outcomes(
    store: object,
    summaries: Sequence[Mapping[str, Any]],
    values: Sequence[Mapping[str, Any]],
    *,
    recorded_at: datetime | None = None,
) -> list[str]:
    """Log changed results of published rows; returns the new event ids."""
    if not isinstance(store, AssessmentOutcomeStore):
        return []
    moment = recorded_at or datetime.now(UTC)
    recorded: list[str] = []
    # A concurrent refresh can take a revision number first. Its result is then
    # the one to compare with, so look again once.
    for _ in range(2):
        pending = pending_assessment_revisions(store, summaries, values, recorded_at=moment)
        appended = [
            item.event_id for item in pending if store.append_assessment_outcome_revision(item)
        ]
        recorded.extend(appended)
        if len(appended) == len(pending):
            break
    return recorded


def _revision(
    row: Mapping[str, Any],
    content: dict[str, Any],
    fingerprint: str,
    previous: AssessmentOutcomeRevision | None,
    recorded_at: datetime,
) -> AssessmentOutcomeRevision:
    key, period = str(row["decision_key"]), str(row["decision_month"])
    number = previous.revision + 1 if previous is not None else 1
    supersedes = previous.event_id if previous is not None else None
    body = {**content, "revision": number, "supersedes": supersedes}
    event_id = f"hla_assess_{_digest(body)[:26]}"
    envelope = {
        **body,
        "event_id": event_id,
        "idempotency_key": f"hla:assessment:{key}:{period}:r{number}",
        "recorded_from": {
            "assessment_id": row["assessment_id"],
            "assessed_at": row["assessed_at"],
        },
    }
    return AssessmentOutcomeRevision(
        event_id=event_id,
        assessment_key=key,
        period=period,
        revision=number,
        supersedes=supersedes,
        content_fingerprint=fingerprint,
        envelope=json.dumps(envelope, sort_keys=True, separators=(",", ":")),
        recorded_at=recorded_at,
    )


def _content(
    row: Mapping[str, Any],
    values: Sequence[Mapping[str, Any]],
    window: dict[str, str],
) -> dict[str, Any]:
    key, period = str(row["decision_key"]), str(row["decision_month"])
    by_key = {str(item["value_key"]): item for item in values}
    reasons = json.loads(str(row["reason_codes_json"]))
    qualified = row["verdict"] != "insufficient_evidence"
    # HA samples corroborate only when measurement entities are mapped.
    sampled = bool(
        set(json.loads(str(row["source_entity_ids_json"]))) - {"battery_savings"}
    )
    expected = int(row["expected_window_count"]) or None
    coverage_known = coverage_is_known(row)
    tariff = json.loads(str(row["tariff_snapshot_json"] or "{}"))
    return {
        "schema_version": ASSESSMENT_REFERENCE_SCHEMA,
        "repo_id": REPO_ID,
        "operation": EXPORT_OPERATION,
        "outcome_ref": f"hla:assessment:{key}:{period}",
        "record_kind": "assessment",
        "is_decision": False,
        "statement": (
            "Retrospective assessment of published evidence. No household decision "
            "was made, recorded or implied."
        ),
        "decision_ref": None,
        "work_ref": None,
        "authority": {
            "owner": REPO_ID,
            "household_authority_transferred": False,
            "actuation_authorized": False,
        },
        "assessment_ref": {
            "assessment_key": key,
            "assessment_version": row["decision_version"],
            "month": period,
            "household_timezone": row["household_timezone"],
        },
        "publication_ref": {
            "publication_key": BATTERY_PLAN_OUTCOME_PUBLICATION_KEY,
            "schema_version": BATTERY_PLAN_OUTCOME_PUBLICATION.schema_version,
            "period": period,
        },
        "observation_window": window,
        "result": row["verdict"],
        "evidence_status": row["evidence_status"],
        "claim_basis": row["claim_basis"],
        "measured": {
            "values": [
                _value(item) for item in values if item["value_role"] == "actual"
            ],
            "expected_window_count": expected,
            "complete_window_count": int(row["complete_window_count"]) if sampled else None,
        },
        "estimates": {
            "claimed": qualified,
            "values": [
                _value(item, withheld=not qualified)
                for item in values
                if item["value_role"] == "estimate"
            ],
        },
        "monthly_cost": {
            "effective": _optional(by_key, _EFFECTIVE_COST_KEY),
            "method": row["cost_basis_method"],
            "inputs": [_optional(by_key, name) for name in _COST_INPUT_KEYS],
        },
        "coverage": {
            "basis": "source_window_counters",
            "coverage_pct": _number(row["coverage_pct"]) if coverage_known else None,
            "is_missing": not coverage_known,
            "expected_window_count": expected,
        },
        "tariff_basis": {
            "snapshot_id": row["tariff_snapshot_id"],
            "tariff_mode": tariff.get("tariff_mode"),
            "calculation_method": row["source_calculation_method"],
            "is_missing": row["tariff_snapshot_id"] is None,
        },
        "gaps": {
            "reason_codes": reasons,
            "missing_fields": json.loads(str(row["missing_fields_json"])),
            "source_freshness_at_assessment": row["freshness_status"],
        },
        "limitations": json.loads(str(row["limitations_json"])),
        "unknown_is_zero": False,
        "evidence_pointer": {
            "href": f"/reports/battery-plan-outcome?decision_month={period}",
        },
        "history_coverage": "revisions_known_since_revision_log_started",
        "excluded": [*EXCLUDED_CONTENT, "source_entity_ids", "source_run_ids"],
    }


def _value(item: Mapping[str, Any], *, withheld: bool = False) -> dict[str, Any]:
    result = {
        "key": item["value_key"],
        "value": None if withheld else _number(item["value_numeric"]),
        "unit": item["unit"],
        "status": item["value_status"],
        "is_missing": bool(item["is_missing"]),
    }
    if withheld:
        result["withheld_reason"] = "insufficient_evidence"
    return result


def _optional(by_key: Mapping[str, Mapping[str, Any]], key: str) -> dict[str, Any]:
    item = by_key.get(key)
    if item is not None:
        return _value(item)
    return {"key": key, "value": None, "unit": "EUR", "status": None, "is_missing": True}


def _number(value: Any) -> str | None:
    """Marts keep four decimals; the text is the same before and after storage."""
    if value is None:
        return None
    return str(Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def _observation_window(month: str) -> dict[str, str] | None:
    try:
        start = date.fromisoformat(f"{month}-01")
    except ValueError:
        return None
    following = (start + timedelta(days=31)).replace(day=1)
    return {"start": start.isoformat(), "end": (following - timedelta(days=1)).isoformat()}


def _digest(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
