"""The imports that count.

One place, so that a later "take back this import" changes every check at once.
In force means passed; a run in force is not necessarily loaded into the
warehouse, so anything that replays runs must check that separately.
"""

from __future__ import annotations

from packages.storage.run_metadata import IngestionRunRecord, RunMetadataStore


def runs_in_force(metadata_repository: RunMetadataStore) -> list[IngestionRunRecord]:
    return [run for run in metadata_repository.list_runs() if run.passed]
