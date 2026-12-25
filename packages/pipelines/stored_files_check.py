"""Can the stored file of every import that counts still be read and booked?

Read-only. Says yes or no per import id and nothing about what the files hold,
so that the answer may be shared.
"""

from __future__ import annotations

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
    books_accounts,
    unbookable_reason,
)
from packages.pipelines.runs_in_force import runs_in_force
from packages.pipelines.stored_files import (
    OriginalUnreadable,
    WholeFiles,
    read_whole_files,
    read_whole_upload,
)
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
    # Everything works from the converted copy alone, but nothing can confirm that copy.
    copy_only = [
        entry["run_id"] for entry in imports if entry["ok"] and not entry["original_whole"]
    ]
    return {
        "status": "failed" if failed or differing else "ok",
        "imports_checked": len(imports),
        "imports_failed": failed,
        "imports_converted_differently": differing,
        "imports_without_original": copy_only,
        "imports": imports,
    }


def _check(run: IngestionRunRecord, blob_store: BlobStore) -> dict[str, Any]:
    account = books_accounts(run.header)
    files: WholeFiles | None = None
    original_whole = True
    try:
        read_whole_upload(run, blob_store)
    except OriginalUnreadable:
        original_whole = False
    try:
        files = read_whole_files(run, blob_store)
    except Exception:  # Whatever a damaged file or the store raises.
        pass
    entry: dict[str, Any] = {
        "run_id": run.run_id,
        "account_import": account,
        "original_whole": original_whole,
        # Everything that reads stored files again asks this.
        "stored_files_whole": files is not None,
    }
    ok = files is not None
    if account:
        entry["amounts_and_dates_valid"] = _is_true(
            lambda: files is not None and unbookable_reason(files.canonical) is None
        )
        ok = ok and entry["amounts_and_dates_valid"]
    entry["ok"] = ok
    if account and files and files.converted and files.source and is_op_export(files.source):
        source, canonical = files.source, files.canonical
        entry["matches_a_new_conversion"] = _is_true(lambda: _converts_to(source, canonical))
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
