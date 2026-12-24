"""The imports that count.

One place, so that taking back an import changes every check at once. In force
means passed and not taken back; a run in force is not necessarily loaded into
the warehouse, so anything that replays runs must check that separately.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.storage.change_record import ChangeRecord
from packages.storage.run_metadata import IngestionRunRecord, RunMetadataStore

#: ``change_record.target_kind`` of an import; the target is its run id and the
#: value ``{"in_force": bool}``.
IMPORT = "import"


@dataclass(frozen=True)
class ImportState:
    """Which imports are out, and the newest change that made it so."""

    seq: int = 0
    taken_back: frozenset[str] = frozenset()


def is_in_force(record: ChangeRecord | None) -> bool:
    # Only an explicit False takes an import out, so that a later release can
    # store more about an import and this one still reads it.
    return record is None or (record.value or {}).get("in_force") is not False


def import_state(metadata_repository: RunMetadataStore) -> ImportState:
    newest: dict[str, ChangeRecord] = {}
    seq = 0
    for record in metadata_repository.list_changes(IMPORT):
        newest[record.target_id] = record
        # The record an import starts with changes nothing.
        if record.prior_seq or not is_in_force(record):
            seq = record.seq
    return ImportState(
        seq, frozenset(run_id for run_id, record in newest.items() if not is_in_force(record))
    )


def taken_back_run_ids(metadata_repository: RunMetadataStore) -> frozenset[str]:
    return import_state(metadata_repository).taken_back


def runs_in_force(metadata_repository: RunMetadataStore) -> list[IngestionRunRecord]:
    taken_back = taken_back_run_ids(metadata_repository)
    return [
        run
        for run in metadata_repository.list_runs()
        if run.passed and run.run_id not in taken_back
    ]


def find_run_in_force(
    metadata_repository: RunMetadataStore, sha256: str, dataset_name: str | None = None
) -> IngestionRunRecord | None:
    """The earliest import of this file that counts."""
    matches = metadata_repository.find_runs_by_sha256(sha256, dataset_name)
    if not matches:
        return None
    taken_back = taken_back_run_ids(metadata_repository)
    return next((run for run in matches if run.run_id not in taken_back), None)
