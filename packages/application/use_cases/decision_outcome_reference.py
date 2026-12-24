"""Portable, versioned outcome references for decisions (HLA-K04).

HLA keeps household authority: the envelope carries *references* (commitment,
publication, evidence pointer), the observation window, the result and
attention/cost coverage — never raw transactions, source rows, evidence
snapshots or credentials. Nothing here sends anything anywhere; callers
(an API route or the worker export command) hand the JSON to an operator or
to a consumer that pulls it.

Naming follows the vuoro conventions recorded in
``docs/plans/2026-10-agentic-ux-and-vuoro-alignment.md``: ``<name>/v1``
schema strings, ``repo_id = homelab-analytics``, ``hla.<noun>.<verb>``
operation names, idempotency keys matching ``^[A-Za-z0-9._:-]{8,128}$`` and a
``resource-changes/v1`` feed shape (``events[{event_id, terminal, data}]``,
``next_cursor``).

Identity and corrections: a decision's history (record, follow-ups,
lifecycle events) is replayed into revisions in the order it was recorded, so
an entry added later always adds a revision, whatever time it was observed at,
and never changes one already exported. Revision ``n`` has a stable
``event_id`` derived from its content, so re-exporting (a retry) yields the
same logical event; any correction — a follow-up, an evidence supersession, a
stop or reopen — produces a new revision whose ``supersedes`` names the
previous ``event_id``.

Unknown stays unknown: operator attention is the minutes entered on
follow-ups. With none entered ``attention.measured_minutes`` is ``null`` with
``capture_coverage = not_captured``; when only some follow-ups carry minutes
the sum of the known ones is ``partial``, never padded. A corrected follow-up
and its corrections are one review, counted once. A realized value
appears only when a follow-up recorded an observed or user-entered one.

``cost`` in the v1 envelope holds the *realized value* of the decision, which
is a benefit or a loss, not what the review cost. Its name, content and place in
the ``event_id`` stay as they are, so events already pulled keep their ids. The
same figures are repeated under the right name as ``realized_value``, and
``review_cost`` says that no such cost is captured. These two and
``deprecated_members`` are not part of the ``event_id``. A v2 would drop ``cost``.

The feed also carries published assessments as ``hla-assessment-reference/v1``
events (``assessment_outcome_reference.py``). They are not decisions and never
change a decision envelope.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from datetime import date
from typing import Any

from packages.application.use_cases.assessment_source_check import source_check_payload
from packages.application.use_cases.decision_ledger import (
    LedgerEntry,
    derive_commitment_state,
    entry_moment,
    evaluate_follow_up_success,
    recording_order,
    review_chains,
    without_corrected,
)
from packages.storage.assessment_outcomes import AssessmentOutcomeStore
from packages.storage.decision_ledger import (
    DecisionFollowUpRecord,
    DecisionLedgerStore,
    DecisionLifecycleEvent,
    DecisionRecord,
)

OUTCOME_REFERENCE_SCHEMA = "hla-outcome-reference/v1"
EVIDENCE_POINTER_SCHEMA = "hla-decision-evidence/v1"
CHANGES_FEED_SCHEMA = "resource-changes/v1"
REPO_ID = "homelab-analytics"
EXPORT_OPERATION = "hla.outcome.export"
IDEMPOTENCY_KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")
# HLA has no way to enter what a review cost in money, and says so.
NOT_CAPTURED_COST = {
    "value_eur": None,
    "capture_coverage": "not_captured",
    "unknown_is_zero": False,
}
# Kept with a stored assessment to notice a corrected mapping; never exported.
SOURCE_MAPPING_MEMBER = "source_mapping_ref"
EXCLUDED_CONTENT = ("raw_transactions", "source_rows", "evidence_snapshot", "credentials")


def build_outcome_references(
    record: DecisionRecord,
    follow_ups: Sequence[DecisionFollowUpRecord],
    events: Sequence[DecisionLifecycleEvent],
) -> list[dict[str, Any]]:
    """Every revision of the decision's outcome reference, oldest first."""
    # Bookkeeping of the evidence trace says nothing about the outcome.
    events = [event for event in events if event.event_kind != "evidence_baseline_adopted"]
    exported = recording_order(follow_ups, events, legacy_key=entry_moment)
    legacy_count = sum(1 for entry in exported if entry.recorded_seq is None)
    states: list[tuple[list[LedgerEntry], date]] = [([], record.created_at.date())]
    for count, entry in enumerate(exported, start=1):
        # Earlier releases dated a revision by the observation, and those stay as sent.
        moment = entry_moment(entry) if entry.recorded_seq is None else entry.created_at
        states.append((exported[:count], moment.date()))
        if count == legacy_count:
            settled = _settled_legacy_state(record, states[-1])
            if settled is not None:
                states.append(settled)
    revisions: list[dict[str, Any]] = []
    previous_event_id: str | None = None
    for index, (timeline, as_of) in enumerate(states, start=1):
        envelope = _envelope(
            record,
            timeline,
            revision=index,
            supersedes=previous_event_id,
            as_of=as_of,
        )
        previous_event_id = envelope["event_id"]
        revisions.append(envelope)
    return revisions


def _settled_legacy_state(
    record: DecisionRecord, state: tuple[list[LedgerEntry], date]
) -> tuple[list[LedgerEntry], date] | None:
    """One more revision where the old replay order left a superseded value newest.

    Entries recorded before ``recorded_seq`` were exported by observation time.
    Those revisions stay as sent; when recording order gives another result, it
    follows them as a correction.
    """
    exported, as_of = state
    follow_ups, events = _split(exported)
    recorded = recording_order(follow_ups, events)

    def result(timeline: Sequence[LedgerEntry]) -> list[Any]:
        envelope = _envelope(record, timeline, revision=0, supersedes=None, as_of=as_of)
        return [
            envelope["evidence_pointer"]["superseded_by"],
            *(
                envelope[key]
                for key in ("result", "cost", "lifecycle_state", "evidence_status", "evidence_effect")
            ),
        ]

    return (recorded, as_of) if result(recorded) != result(exported) else None


def _split(
    timeline: Sequence[LedgerEntry],
) -> tuple[list[DecisionFollowUpRecord], list[DecisionLifecycleEvent]]:
    return (
        [entry for entry in timeline if isinstance(entry, DecisionFollowUpRecord)],
        [entry for entry in timeline if isinstance(entry, DecisionLifecycleEvent)],
    )


def latest_outcome_reference(
    store: DecisionLedgerStore, decision_id: str
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    record = store.get_decision_record(decision_id)
    revisions = build_outcome_references(
        record,
        store.list_decision_follow_ups(decision_id),
        store.list_decision_lifecycle_events(decision_id),
    )
    return revisions[-1], revisions


def outcome_reference_feed(
    store: DecisionLedgerStore,
    *,
    decision_key: str | None = None,
    include_history: bool = True,
) -> dict[str, Any]:
    """A ``resource-changes/v1`` shaped feed of outcome-reference revisions.

    Decision events come first, then assessment events as they were stored.
    ``decision_key`` also selects assessments made against that definition.
    """
    events: list[dict[str, Any]] = []
    for record in sorted(
        store.list_decision_records(decision_key=decision_key),
        key=lambda item: (item.created_at, item.decision_id),
    ):
        revisions = build_outcome_references(
            record,
            store.list_decision_follow_ups(record.decision_id),
            store.list_decision_lifecycle_events(record.decision_id),
        )
        for envelope in revisions if include_history else revisions[-1:]:
            events.append(
                {
                    "event_id": envelope["event_id"],
                    # A stopped commitment can be reopened or its follow-up
                    # corrected, so no revision is final.
                    "terminal": False,
                    "data": envelope,
                }
            )
    if isinstance(store, AssessmentOutcomeStore):
        events.extend(
            _assessment_events(store, assessment_key=decision_key, include_history=include_history)
        )
    return {
        "schema_version": CHANGES_FEED_SCHEMA,
        "repo_id": REPO_ID,
        "events": events,
        "next_cursor": None,
    }


def _assessment_events(
    store: AssessmentOutcomeStore, *, assessment_key: str | None, include_history: bool
) -> list[dict[str, Any]]:
    revisions = store.list_assessment_outcome_revisions(assessment_key=assessment_key)
    if not include_history:
        # Ordered by revision, so the last one per period wins.
        revisions = list(
            {(item.assessment_key, item.period): item for item in revisions}.values()
        )
    kept = {
        (check.assessment_key, check.period): source_check_payload(check)
        for check in store.list_assessment_source_checks(assessment_key=assessment_key)
        if check.state == "kept"
    }
    newest = {(item.assessment_key, item.period): item.event_id for item in revisions}
    return [
        {
            "event_id": revision.event_id,
            # A closed month can still be corrected, so no revision is final.
            "terminal": False,
            "data": {
                **{
                    key: value
                    for key, value in json.loads(revision.envelope).items()
                    if key != SOURCE_MAPPING_MEMBER
                },
                # Nobody enters time or cost for an assessment. Said on export,
                # so that stored events say it too and keep their ids.
                "attention": _attention([]),
                "review_cost": dict(NOT_CAPTURED_COST),
            },
            # About the source now, not about the result: outside ``data``.
            "source_check": (
                kept.get((revision.assessment_key, revision.period))
                if newest[(revision.assessment_key, revision.period)] == revision.event_id
                else None
            ),
        }
        for revision in revisions
    ]


def _envelope(
    record: DecisionRecord,
    timeline: Sequence[LedgerEntry],
    *,
    revision: int,
    supersedes: str | None,
    as_of: date,
) -> dict[str, Any]:
    follow_ups, events = _split(timeline)
    lifecycle = derive_commitment_state(
        record, follow_ups, events, today=as_of, timeline=timeline
    )
    standing, _ = _split(without_corrected(timeline))
    latest = standing[-1] if standing else None
    success = evaluate_follow_up_success(record, latest) if latest is not None else None
    result = _result(latest, success)
    corrections = [
        {"follow_up_id": item.follow_up_id, "corrects": item.corrects_follow_up_id}
        for item in follow_ups
        if item.corrects_follow_up_id is not None
    ]
    commitment = record.commitment
    lineage = json.loads(record.lineage_reference)
    fingerprint = (
        commitment.evidence_fingerprint if commitment is not None else lineage.get("evidence_fingerprint")
    )
    body: dict[str, Any] = {
        "schema_version": OUTCOME_REFERENCE_SCHEMA,
        "repo_id": REPO_ID,
        "operation": EXPORT_OPERATION,
        "outcome_ref": f"hla:decision:{record.decision_id}",
        "revision": revision,
        "supersedes": supersedes,
        "authority": {
            "owner": REPO_ID,
            "household_authority_transferred": False,
            "actuation_authorized": False,
        },
        "commitment_ref": {
            "decision_key": record.decision_key,
            "decision_version": record.decision_version,
            "decision_id": record.decision_id,
            "outcome": record.outcome,
            "is_non_decision": record.is_non_decision,
            "decided_at": record.effective_decided_at.isoformat(),
        },
        # Only what the owner supplied; HLA never invents a link.
        "work_ref": (
            {"ref": record.work_ref, "supplied_by": "owner"}
            if record.work_ref is not None
            else None
        ),
        "publication_ref": {
            "publication_key": record.subject_publication_key,
            "schema_version": record.subject_schema_version,
            "period": record.subject_period,
            "row_ref": record.subject_row_ref,
            "evidence_fingerprint": fingerprint,
        },
        "observation_window": (
            {
                "start": commitment.observation_window_start.isoformat(),
                "end": commitment.observation_window_end.isoformat(),
            }
            if commitment is not None
            else None
        ),
        "result": result,
        "verdict_at_decision": record.subject_verdict,
        "lifecycle_state": lifecycle["state"],
        "evidence_status": lifecycle["evidence_status"],
        "evidence_effect": latest.evidence_effect if latest is not None else None,
        "attention": _attention(follow_ups),
        "cost": {
            "realized_value_eur": (
                str(latest.realized_value_eur)
                if latest is not None and latest.realized_value_eur is not None
                else None
            ),
            "value_status": latest.realized_value_status if latest is not None else None,
            "capture_coverage": (
                "captured"
                if latest is not None and latest.realized_value_eur is not None
                else "not_captured"
            ),
            "unknown_is_zero": False,
        },
        "evidence_pointer": {
            "schema_version": EVIDENCE_POINTER_SCHEMA,
            "href": f"/control/decisions/{record.decision_id}",
            "decision_id": record.decision_id,
            "row_ref": record.subject_row_ref,
            "evidence_fingerprint": fingerprint,
            "lineage_publication_keys": list(
                lineage.get("publication_keys") or [record.subject_publication_key]
            ),
            "follow_up_ids": [item.follow_up_id for item in follow_ups],
            "lifecycle_event_ids": [item.event_id for item in events],
            "superseded_by": lifecycle["superseded_by"],
            **({"follow_up_corrections": corrections} if corrections else {}),
        },
        "excluded": list(EXCLUDED_CONTENT),
    }
    digest = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()
    body["event_id"] = f"hla_outref_{digest[:26]}"
    body["idempotency_key"] = f"hla:outcome:{record.decision_id}:r{revision}"
    body["realized_value"] = {
        "value_eur": body["cost"]["realized_value_eur"],
        **{k: v for k, v in body["cost"].items() if k != "realized_value_eur"},
    }
    body["review_cost"] = dict(NOT_CAPTURED_COST)
    body["deprecated_members"] = {"cost": "realized_value"}
    return body


def _attention(follow_ups: Sequence[DecisionFollowUpRecord]) -> dict[str, Any]:
    """Operator minutes per review, corrected ones once; unknown is never zero."""
    reviews = review_chains(follow_ups)
    known = [
        minutes[-1]
        for chain in reviews
        if (minutes := [i.attention_minutes for i in chain if i.attention_minutes is not None])
    ]
    if not known:
        coverage = "not_captured"
    elif len(known) == len(reviews):
        coverage = "captured"
    else:
        coverage = "partial"
    return {
        "measured_minutes": sum(known) if known else None,
        "capture_coverage": coverage,
        "unknown_is_zero": False,
    }


def _result(latest: DecisionFollowUpRecord | None, success: str | None) -> str:
    """accepted / rejected / insufficient_evidence / pending — never inferred."""
    if latest is None:
        return "pending"
    if latest.evidence_effect in {"exposed_source_defect", "exposed_model_defect"}:
        return "insufficient_evidence"
    if success == "met":
        return "accepted"
    if success == "not_met":
        return "rejected"
    return "insufficient_evidence"
