"""What a battery-plan outcome row may state, whichever release wrote it.

An ``insufficient_evidence`` month carries no estimate, even when the source
offered a figure: a number next to "no savings claim can be made" is read as
one. Coverage nobody attested is unknown; the mart column is ``NOT NULL`` and
holds 0 for it, so readers get ``None`` instead. The rules are applied when
rows are built and again when they are read, because rows written by earlier
releases stay published until a month is assessed again.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

WITHHELD_NOTE = "Withheld: the evidence is insufficient, so no estimate is stated."

# The source gave no usable window counters for the month.
_COVERAGE_UNKNOWN_REASONS = frozenset(
    {"monthly_window_counters_missing", "monthly_window_counters_invalid"}
)


def coverage_is_known(summary: Mapping[str, Any]) -> bool:
    reasons = set(json.loads(str(summary["reason_codes_json"])))
    return bool(int(summary["expected_window_count"])) and not (
        _COVERAGE_UNKNOWN_REASONS & reasons
    )


def disclose_outcome(
    summary: Mapping[str, Any], values: Sequence[Mapping[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Apply the rules to one month in its stored form; safe to repeat."""
    row = dict(summary)
    disclosed = [dict(value) for value in values]
    missing = list(json.loads(str(row["missing_fields_json"])))
    if row["verdict"] == "insufficient_evidence":
        row["estimated_savings_eur"] = None
        row["estimated_net_benefit_eur"] = None
        for value in disclosed:
            # A value the source never supplied keeps its own note.
            if value["value_role"] == "estimate" and not value["is_missing"]:
                value.update(value_numeric=None, is_missing=True, note=WITHHELD_NOTE)
    if not coverage_is_known(row):
        for value in disclosed:
            if value["value_key"] == "coverage_pct":
                value.update(value_numeric=None, is_missing=True)
        if "coverage_pct" not in missing:
            missing.append("coverage_pct")
            order = {str(value["value_key"]): value["display_order"] for value in disclosed}
            missing.sort(key=lambda key: order.get(key, len(order) + 1))
            row["missing_fields_json"] = json.dumps(missing, separators=(",", ":"))
    return row, disclosed


def outcome_rows_for_readers(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for source in rows:
        row, _ = disclose_outcome(source, [])
        if not coverage_is_known(row):
            row["coverage_pct"] = None
        result.append(row)
    return result


def outcome_values_for_readers(
    rows: Sequence[Mapping[str, Any]], values: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    by_id = {row["assessment_id"]: row for row in rows}
    result = []
    for value in values:
        row = by_id.get(value["assessment_id"])
        result.append(dict(value) if row is None else disclose_outcome(row, [value])[1][0])
    return result
