"""The imports that count.

One place, so that taking back an import changes every check at once. In force
means passed and not taken back; a run in force is not necessarily loaded into
the warehouse, so anything that replays runs must check that separately.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from packages.storage.change_record import ChangeRecord
from packages.storage.run_metadata import IngestionRunRecord, RunMetadataStore

#: ``change_record.target_kind`` of an import; the target is its run id and the
#: value ``{"in_force": bool}``.
IMPORT = "import"
#: An answer about a recipient's number; see ``own_numbers``.
OWN_ACCOUNT = "own_account"
#: An answer about whether two files' rows are one booking; see ``same_bookings``.
SAME_BOOKING = "same_booking"
#: The answers that change what the figures count.
ANSWERS = (OWN_ACCOUNT, SAME_BOOKING)


class ChangeReader(Protocol):
    def list_changes(
        self, target_kind: str, target_id: str | None = None
    ) -> list[ChangeRecord]: ...


class ImportTakenBack(Exception):
    """The import no longer counts, so its rows must not be loaded."""

    def __init__(self, run_id: str | None) -> None:
        super().__init__(f"import {run_id} was taken back")
        self.run_id = run_id


@dataclass(frozen=True)
class ImportState:
    """Which imports are out, and the newest change to what the figures count."""

    seq: int = 0
    taken_back: frozenset[str] = frozenset()


def is_in_force(record: ChangeRecord | None) -> bool:
    # Only an explicit False takes an import out, so that a later release can
    # store more about an import and this one still reads it.
    return record is None or (record.value or {}).get("in_force") is not False


def import_state(metadata_repository: ChangeReader) -> ImportState:
    newest: dict[str, ChangeRecord] = {}
    seq = 0
    for record in metadata_repository.list_changes(IMPORT):
        newest[record.target_id] = record
        # The record an import starts with changes nothing.
        if record.prior_seq or not is_in_force(record):
            seq = record.seq
    for kind in ANSWERS:
        for record in metadata_repository.list_changes(kind):
            seq = max(seq, record.seq)
    return ImportState(
        seq, frozenset(run_id for run_id, record in newest.items() if not is_in_force(record))
    )


def taken_back_run_ids(metadata_repository: ChangeReader) -> frozenset[str]:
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
    return _find_run(metadata_repository, sha256, dataset_name, taken_back=False)


def find_taken_back_run(
    metadata_repository: RunMetadataStore, sha256: str, dataset_name: str | None = None
) -> IngestionRunRecord | None:
    """The earliest import of this file that was taken back."""
    return _find_run(metadata_repository, sha256, dataset_name, taken_back=True)


def _find_run(
    metadata_repository: RunMetadataStore,
    sha256: str,
    dataset_name: str | None,
    *,
    taken_back: bool,
) -> IngestionRunRecord | None:
    matches = metadata_repository.find_runs_by_sha256(sha256, dataset_name)
    if not matches:
        return None
    out = taken_back_run_ids(metadata_repository)
    return next((run for run in matches if (run.run_id in out) == taken_back), None)
