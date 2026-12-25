from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PromotionResult:
    """Summary of a completed run promotion."""

    run_id: str
    facts_loaded: int
    marts_refreshed: list[str]
    publication_keys: list[str] = field(default_factory=list)
    skipped: bool = False
    skip_reason: str | None = None
    # Set when the run was promoted for a configured source asset; recorded
    # as the landing hop of the publication lineage.
    source_asset_id: str | None = None
    # For a file whose rows are kept per import: how many are new, already here
    # or change a value, in words.
    file_outcome: dict[str, Any] | None = None
