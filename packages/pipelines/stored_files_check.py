"""Can the stored file of every import that counts still be read and booked?

Read-only. Says yes or no per import id and nothing about what the files hold,
so that the answer may be shared.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

from packages.domains.finance.pipelines.account_transactions import (
    load_canonical_transactions_bytes,
)
from packages.domains.finance.pipelines.op_account_export import (
    convert_op_export,
    is_op_export,
)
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
    # The converters of all releases agree on an account export, so most likely the
    # copy was changed. A file imported through a column mapping may differ too.
    differing = [
        entry["run_id"] for entry in imports if entry.get("matches_a_new_conversion") is False
    ]
    return {
        "status": "failed" if failed or differing else "ok",
        "imports_checked": len(imports),
        "imports_failed": failed,
        "imports_converted_differently": differing,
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
    except Exception:  # Whatever a damaged file raises.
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
        entry["amounts_and_dates_valid"] = _is_true(
            lambda: booked is not None and unbookable_reason(booked) is None
        )
        entry["row_count_as_recorded"] = _is_true(
            lambda: len(load_canonical_transactions_bytes(booked or b"")) == run.row_count
        )
        entry["overlap_check_reads_it"] = _is_true(lambda: bool(_read_run(run, blob_store)))
    entry["ok"] = all(value for key, value in entry.items() if key != "account_import")
    if account and original and is_op_export(original) and booked is not original:
        entry["matches_a_new_conversion"] = _is_true(lambda: _converts_to(original, booked or b""))
    return entry


def _is_true(check: Callable[[], bool]) -> bool:
    """One damaged file must not hide the answer for the others."""
    try:
        return check()
    except Exception:  # Whatever a damaged file raises.
        return False


def _converts_to(original: bytes, booked: bytes) -> bool:
    rows = load_canonical_transactions_bytes(booked)
    converted = convert_op_export(original, account_id=rows[0].account_id)
    return load_canonical_transactions_bytes(converted.canonical_bytes) == rows
