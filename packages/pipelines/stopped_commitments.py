"""Which proposals a stopped commitment silences (HLA-K01).

A stopped commitment makes no new proactive proposal. The surfaces that propose
a review on their own (attention items, morning brief, assistant, policy
verdicts) ask here. Readers who open a report or the ledger still see every
row and the whole history, and dated facts such as a contract renewal stay.

A stop covers the commitment's own period while no other commitment on that
period is live. Where each period is another look at the same subject
(``DecisionDefinition.recurring_subject``), a stop of every commitment also
covers periods nobody decided on, so next month's result does not raise the
question the household ended. A new decision or a reopen lifts it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from packages.domains.utilities.battery_plan_decision import (
    BATTERY_PLAN_DECISION,
    BATTERY_PLAN_OUTCOME_PUBLICATION_KEY,
    BATTERY_PLAN_OUTCOME_VALUES_PUBLICATION_KEY,
)
from packages.domains.utilities.energy_contract_decision import ENERGY_CONTRACT_DECISION
from packages.platform.decision_definitions import DecisionDefinition
from packages.storage.decision_ledger import DecisionLedgerStore, commitment_is_stopped

# Publications whose rows state the case for a review, and the column that names
# the decision period. Prices, usage and renewals are facts and are not listed.
_PROPOSING_PUBLICATIONS: dict[str, tuple[DecisionDefinition, str]] = {
    BATTERY_PLAN_OUTCOME_PUBLICATION_KEY: (BATTERY_PLAN_DECISION, "decision_month"),
    BATTERY_PLAN_OUTCOME_VALUES_PUBLICATION_KEY: (BATTERY_PLAN_DECISION, "decision_month"),
    "mart_contract_review_candidates": (ENERGY_CONTRACT_DECISION, "contract_id"),
}


@dataclass(frozen=True)
class StoppedCommitments:
    """``(decision_key, period)`` pairs by whether any commitment on them is live."""

    stopped: frozenset[tuple[str, str]] = field(default_factory=frozenset)
    live: frozenset[tuple[str, str]] = field(default_factory=frozenset)

    def covers(self, definition: DecisionDefinition, period: str | None) -> bool:
        key = definition.decision_key
        if period is not None and (key, period) in self.live:
            return False
        if period is not None and (key, period) in self.stopped:
            return True
        return (
            definition.recurring_subject
            and any(item == key for item, _ in self.stopped)
            and not any(item == key for item, _ in self.live)
        )

    def covers_row(self, publication_key: str, row: Mapping[str, Any]) -> bool:
        proposing = _PROPOSING_PUBLICATIONS.get(publication_key)
        if proposing is None:
            return False
        definition, column = proposing
        period = row.get(column)
        return self.covers(definition, str(period) if period is not None else None)

    def without_stopped(
        self, publication_key: str, rows: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], bool]:
        """The rows a rule may compare, and whether the stop leaves it none to.

        A rule compares the first row. One row per subject (contracts) drops the
        stopped ones. A recurring subject keeps them all: the next row is an
        older period and must not stand in for the stopped one.
        """
        proposing = _PROPOSING_PUBLICATIONS.get(publication_key)
        if not rows or proposing is None:
            return rows, False
        if proposing[0].recurring_subject:
            return rows, self.covers_row(publication_key, rows[0])
        kept = [row for row in rows if not self.covers_row(publication_key, row)]
        return kept, not kept


def read_stopped_commitments(store: object) -> StoppedCommitments:
    if not isinstance(store, DecisionLedgerStore):
        return StoppedCommitments()
    stopped: set[tuple[str, str]] = set()
    live: set[tuple[str, str]] = set()
    for record in store.list_decision_records():
        events = store.list_decision_lifecycle_events(record.decision_id)
        target = stopped if commitment_is_stopped(events) else live
        target.add((record.decision_key, record.subject_period))
    return StoppedCommitments(frozenset(stopped - live), frozenset(live))


def without_stopped_reviews(
    items: list[dict[str, Any]],
    store: object,
    review_candidates: Callable[[], Sequence[Mapping[str, Any]]],
) -> list[dict[str, Any]]:
    """Attention items without contract reviews the household has stopped.

    Item ids are opaque, so they are built from the candidate rows, as the mart
    builds them, and never taken apart. An id that a live contract shares stays.
    """
    commitments = read_stopped_commitments(store)
    if not commitments.stopped or not any(
        item.get("item_type") == "contract_review" for item in items
    ):
        return items
    ids: dict[bool, set[str]] = {True: set(), False: set()}
    for row in review_candidates():
        silenced = commitments.covers_row("mart_contract_review_candidates", row)
        ids[silenced].add(f"review_{row.get('contract_id')}_{row.get('reason')}")
    silenced_ids = ids[True] - ids[False]
    return [
        item
        for item in items
        if item.get("item_type") != "contract_review" or item.get("item_id") not in silenced_ids
    ]
