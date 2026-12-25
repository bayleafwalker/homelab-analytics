"""Can the stored file of every import that counts still be read and booked?

Read-only. Says yes or no per import id and nothing about what the files hold,
so that the answer may be shared.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from packages.pipelines.account_overlap import (
    _read_run,
    books_accounts,
    unbookable_reason,
)
from packages.pipelines.runs_in_force import runs_in_force
from packages.storage.blob import BlobStore
from packages.storage.run_metadata import IngestionRunRecord, RunMetadataStore


def check_stored_files(
    metadata_repository: RunMetadataStore, blob_store: BlobStore
) -> dict[str, Any]:
    imports = [_check(run, blob_store) for run in runs_in_force(metadata_repository)]
    failed = [entry["run_id"] for entry in imports if not entry["ok"]]
    return {
        "status": "failed" if failed else "ok",
        "imports_checked": len(imports),
        "imports_failed": failed,
        "imports": imports,
    }


def _check(run: IngestionRunRecord, blob_store: BlobStore) -> dict[str, Any]:
    def read(locator: str) -> bytes | None:
        try:
            return blob_store.read_bytes(locator)
        except Exception:  # Every store raises its own type.
            return None

    original = read(run.raw_path)
    booked = original
    manifest_readable = False
    try:
        manifest = json.loads(read(run.manifest_path) or b"")
        # The rows as they were booked, where the upload was converted.
        if manifest.get("canonical_path"):
            booked = read(manifest["canonical_path"])
        manifest_readable = True
    except (ValueError, AttributeError):
        pass
    account = books_accounts(run.header)
    entry: dict[str, Any] = {
        "run_id": run.run_id,
        "account_import": account,
        "manifest_readable": manifest_readable,
        "original_unchanged": original is not None
        and hashlib.sha256(original).hexdigest() == run.sha256,
        "booked_rows_readable": booked is not None,
    }
    if account:
        entry["amounts_and_dates_valid"] = (
            booked is not None and unbookable_reason(booked) is None
        )
        entry["overlap_check_reads_it"] = _overlap_check_reads(run, blob_store)
    entry["ok"] = all(value for key, value in entry.items() if key != "account_import")
    return entry


def _overlap_check_reads(run: IngestionRunRecord, blob_store: BlobStore) -> bool:
    """As the check of every account upload reads it."""
    try:
        _read_run(run, blob_store)
    except Exception:  # As there: whatever a damaged file raises.
        return False
    return True
