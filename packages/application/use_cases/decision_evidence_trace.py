"""Trace evidence corrections to the decisions made on that evidence (HLA-K02).

When a source window is re-landed, a tariff snapshot is revised or an entity
mapping changes, the affected publication is recomputed and its row gets a
new assessment. This use case compares, per decision record, the evidence
fingerprint pinned at record time with the current subject row for the same
period:

- same evidence → the decision stands, even if the row was re-assessed or read
  from a newer source snapshot, and even if a moving window gained its next
  ordinary period (``DecisionDefinition.changed_evidence``);
- different evidence → an ``evidence_superseded`` lifecycle event names the
  changed components, their correction kinds, the affected publications, the
  superseded and superseding row references, the source version and the
  review triggers that fired. The commitment becomes ``review_required``.

A figure that a verdict withholds (``DecisionWithheldEvidence``) is not
compared. So neither the release that began to withhold it nor a rollback
reads as a correction.

Only the decision's own period is compared, so corrections to other periods
leave it valid. Each event keeps the evidence it announced
(``superseding_evidence``), and the current row is also compared with the
newest event: a repeated delivery records nothing, while evidence that changes
again does, also when it returns to an earlier state (``restored`` marks a
return to what the decision was made on).

Events of releases that did not keep that evidence cannot be compared. When
what they announced can be the current state, it is taken as announced and
stored in an ``evidence_baseline_adopted`` event, which asks for no review and
is not exported. A correction that landed between such an event and the first
trace after the upgrade is not told apart from it.

The original evidence snapshot is never touched: it stays reconstructible next
to the pointer to the newer assessment.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import partial
from typing import Any

from packages.platform.decision_definitions import (
    DecisionDefinition,
    DecisionSubjectEvidence,
    evidence_fingerprint,
)
from packages.storage.decision_ledger import (
    DecisionActor,
    DecisionLedgerStore,
    DecisionLifecycleEvent,
    DecisionLifecycleEventCreate,
    DecisionRecord,
)

TRACE_ACTOR = DecisionActor(
    actor="hla-evidence-trace",
    actor_role=None,
    actor_auth_provider="system",
    actor_authenticated=False,
)


_SOURCE_VERSION_KEYS = (
    "assessment_id",
    "assessed_at",
    "source_run_ids",
    "tariff_snapshot_id",
    "source_report_ingested_at",
)


@dataclass(frozen=True)
class EvidenceTraceResult:
    decision_id: str
    decision_key: str
    subject_period: str
    # unchanged | superseded | restored | already_recorded | subject_unpublished | untraceable
    status: str
    changed_components: tuple[str, ...] = ()
    correction_kinds: tuple[str, ...] = ()
    superseding_row_ref: str | None = None
    event_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "decision_key": self.decision_key,
            "subject_period": self.subject_period,
            "status": self.status,
            "changed_components": list(self.changed_components),
            "correction_kinds": list(self.correction_kinds),
            "superseding_row_ref": self.superseding_row_ref,
            "event_id": self.event_id,
        }


@dataclass(frozen=True)
class EvidenceTraceReport:
    traced_at: datetime
    results: tuple[EvidenceTraceResult, ...]
    affected_publication_keys: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for result in self.results:
            counts[result.status] = counts.get(result.status, 0) + 1
        return {
            "traced_at": self.traced_at.isoformat(),
            "counts": counts,
            "affected_publication_keys": list(self.affected_publication_keys),
            "results": [result.as_dict() for result in self.results],
        }


def trace_evidence_corrections(
    store: DecisionLedgerStore,
    *,
    definition_lookup: Callable[[str], DecisionDefinition | None],
    subject_reader: Callable[[str, str], DecisionSubjectEvidence | None],
    snapshot_components: Callable[[str, Mapping[str, Any]], dict[str, Any] | None],
    decision_key: str | None = None,
    now: datetime | None = None,
) -> EvidenceTraceReport:
    traced_at = now or datetime.now(UTC)
    results: list[EvidenceTraceResult] = []
    affected: set[str] = set()
    current_by_subject: dict[tuple[str, str], DecisionSubjectEvidence | None] = {}
    for record in store.list_decision_records(decision_key=decision_key):
        key = (record.decision_key, record.subject_period)
        if key not in current_by_subject:
            current_by_subject[key] = subject_reader(*key)
        result, publications = _trace_one(
            store,
            record,
            current=current_by_subject[key],
            definition=definition_lookup(record.decision_key),
            snapshot_components=snapshot_components,
            traced_at=traced_at,
        )
        results.append(result)
        affected.update(publications)
    return EvidenceTraceReport(
        traced_at=traced_at,
        results=tuple(results),
        affected_publication_keys=tuple(sorted(affected)),
    )


def pinned_evidence_components(
    record: DecisionRecord,
    snapshot_components: Callable[[str, Mapping[str, Any]], dict[str, Any] | None],
) -> dict[str, Any] | None:
    """Evidence pinned with the decision.

    Fields that a later release began to compare are read from the stored
    evidence snapshot, so an upgrade does not look like a correction.
    """
    snapshot = snapshot_components(record.decision_key, json.loads(record.evidence_snapshot))
    if record.commitment is None:
        return snapshot
    pinned = dict(json.loads(record.commitment.evidence_components))
    for component, fields in (snapshot or {}).items():
        if isinstance(fields, dict) and isinstance(pinned.get(component), dict):
            pinned[component] = {**fields, **pinned[component]}
    return pinned


def _component_label(definition: DecisionDefinition, component: str) -> str:
    declared = definition.evidence_component(component)
    return declared.label if declared is not None else component


def _source_version(lineage: Mapping[str, Any]) -> dict[str, Any]:
    return {key: lineage[key] for key in _SOURCE_VERSION_KEYS if key in lineage}


def _newest_evidence_event(
    store: DecisionLedgerStore, decision_id: str
) -> tuple[DecisionLifecycleEvent | None, int]:
    """The event that last announced this decision's evidence, and how many did."""
    events = [
        event
        for event in store.list_decision_lifecycle_events(decision_id)
        if event.event_kind in ("evidence_superseded", "evidence_baseline_adopted")
    ]
    return (events[-1] if events else None), len(events)


def _trace_one(
    store: DecisionLedgerStore,
    record: DecisionRecord,
    *,
    current: DecisionSubjectEvidence | None,
    definition: DecisionDefinition | None,
    snapshot_components: Callable[[str, Mapping[str, Any]], dict[str, Any] | None],
    traced_at: datetime,
) -> tuple[EvidenceTraceResult, set[str]]:
    base = partial(
        EvidenceTraceResult,
        decision_id=record.decision_id,
        decision_key=record.decision_key,
        subject_period=record.subject_period,
    )
    if current is None:
        return base(status="subject_unpublished"), set()
    pinned = pinned_evidence_components(record, snapshot_components)
    if pinned is None or definition is None:
        return base(status="untraceable"), set()
    changed, verdict_moved = definition.changed_evidence(
        pinned,
        current.evidence_components,
        verdict_before=record.subject_verdict,
        verdict_after=current.verdict,
    )
    differs = bool(changed) or verdict_moved
    known, announced = _newest_evidence_event(store, record.decision_id)
    known_details = json.loads(known.details) if known is not None else {}
    already_recorded = base(
        status="already_recorded",
        changed_components=changed,
        superseding_row_ref=current.row_ref,
        event_id=known.event_id if known is not None else None,
    )
    adopts = False
    if known is None:
        if not differs:
            return base(status="unchanged"), set()
    elif "superseding_evidence" not in known_details:
        # With nothing different, today's evidence becomes the baseline, so a
        # later correction is compared with it and not taken for this event's.
        adopts = not differs or (
            known_details.get("verdict_after") == current.verdict
            and set(changed) <= set(known_details.get("changed_components") or ())
        )
    else:
        since, moved_since = definition.changed_evidence(
            known_details["superseding_evidence"],
            current.evidence_components,
            verdict_before=known_details["verdict_after"],
            verdict_after=current.verdict,
        )
        if not since and not moved_since:
            return (already_recorded if differs else base(status="unchanged")), set()
        if not differs:
            changed = since
    restored = not differs
    kinds = tuple(
        sorted(
            {
                declared.correction_kind
                for component in changed
                if (declared := definition.evidence_component(component)) is not None
            }
        )
    )
    triggers = list(definition.triggers_for_components(changed))
    if current.verdict != record.subject_verdict:
        triggers.extend(
            trigger.key for trigger in definition.review_triggers if trigger.kind == "verdict_change"
        )
    lineage = json.loads(record.lineage_reference)
    publications = sorted(
        {
            *[str(key) for key in lineage.get("publication_keys") or [record.subject_publication_key]],
            current.publication_key,
        }
    )
    superseding_fingerprint = current.evidence_fingerprint
    labels = [_component_label(definition, component) for component in changed]
    details = {
        "superseded_row_ref": record.subject_row_ref,
        "superseded_fingerprint": lineage.get("evidence_fingerprint")
        or evidence_fingerprint(pinned),
        "superseding_row_ref": current.row_ref,
        "superseding_fingerprint": superseding_fingerprint,
        "superseding_publication_key": current.publication_key,
        "superseding_schema_version": current.schema_version,
        "affected_publication_keys": publications,
        "changed_components": list(changed),
        "correction_kinds": list(kinds),
        "triggered_reviews": triggers,
        "verdict_before": record.subject_verdict,
        "verdict_after": current.verdict,
        "source_version": _source_version(current.lineage_reference),
        "traced_at": traced_at.isoformat(),
        "restored": restored,
        # For the next comparison; stays in HLA (see ``derive_commitment_state``).
        "superseding_evidence": current.evidence_components,
    }
    if adopts and not differs:
        reason = (
            f"Evidence of {current.row_ref} matches what the decision was recorded on; "
            "kept as the baseline for later comparisons."
        )
    elif adopts:
        reason = (
            f"Evidence of {current.row_ref} taken as what event "
            f"{already_recorded.event_id} announced; no new review."
        )
    elif restored:
        reason = (
            f"Evidence of {current.row_ref} again matches what the decision was recorded on "
            f"({', '.join(labels)} changed back)."
        )
    elif verdict_moved:
        reason = (
            f"Newer periods moved the verdict from {record.subject_verdict} to "
            f"{current.verdict} ({current.row_ref}); nothing was corrected."
        )
    else:
        reason = (
            "Evidence superseded by a newer assessment "
            f"({current.row_ref}): {', '.join(labels)} changed."
        )
    kind = "evidence_baseline_adopted" if adopts else "evidence_superseded"
    event, created = store.append_decision_lifecycle_event(
        DecisionLifecycleEventCreate(
            event_id=f"dle_{uuid.uuid4().hex}",
            decision_id=record.decision_id,
            event_kind=kind,
            # Numbered, because the same evidence can come back after another change.
            dedupe_key=(
                f"{record.decision_id}:evidence:{announced + 1}:{superseding_fingerprint}"
            ),
            reason_code=kind,
            reason=reason,
            details=json.dumps(details, sort_keys=True, separators=(",", ":"), default=str),
            actor=TRACE_ACTOR,
            occurred_at=traced_at,
            created_at=traced_at,
        )
    )
    if adopts:
        return (already_recorded if differs else base(status="unchanged")), set()
    return (
        base(
            status=(
                "already_recorded" if not created else "restored" if restored else "superseded"
            ),
            changed_components=changed,
            correction_kinds=kinds,
            superseding_row_ref=current.row_ref,
            event_id=event.event_id,
        ),
        set(publications),
    )
