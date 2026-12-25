"""The kept files of an import, checked against what was recorded at landing.

An emptied or cut-off CSV still parses, only with fewer rows, so parsing proves
nothing. Every release recorded the checksum and the row count.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # The landing service imports this through account_overlap.
    from packages.storage.blob import BlobStore
    from packages.storage.run_metadata import IngestionRunRecord


@dataclass(frozen=True)
class WholeFiles:
    #: The upload, or None if it is gone and only its converted copy is left.
    source: bytes | None
    #: What is booked: the converted copy, or the upload itself.
    canonical: bytes
    converted: bool


class OriginalUnreadable(ValueError):
    """The upload itself is missing or changed; a converted copy may still be there."""


def read_whole_upload(run: IngestionRunRecord, blob_store: BlobStore) -> bytes:
    try:
        source = blob_store.read_bytes(run.raw_path)
    except Exception as exc:  # Every store raises its own type.
        raise OriginalUnreadable(f"the upload of import {run.run_id} is missing") from exc
    # Without a recorded checksum there is nothing to compare; no release did that.
    if run.sha256 and hashlib.sha256(source).hexdigest() != run.sha256:
        raise OriginalUnreadable(f"the upload of import {run.run_id} is not as it was recorded")
    return source


def read_whole_files(run: IngestionRunRecord, blob_store: BlobStore) -> WholeFiles:
    """Raises, as the store does or ValueError, unless the files are whole."""
    manifest = json.loads(blob_store.read_bytes(run.manifest_path).decode("utf-8"))
    canonical_path = manifest.get("canonical_path")
    if not canonical_path:
        source = read_whole_upload(run, blob_store)
        return WholeFiles(source, source, False)
    upload: bytes | None = None
    try:
        upload = read_whole_upload(run, blob_store)
    except OriginalUnreadable as exc:
        # A mapped file may carry references without being an export, so the
        # copy alone does not tell its kind; a converted export's does.
        changed = exc.__cause__ is None
        if changed or (manifest.get("context") or {}).get("column_mapping_id"):
            raise
    return WholeFiles(upload, read_whole_copy(run, blob_store, canonical_path), True)


def read_whole_copy(
    run: IngestionRunRecord, blob_store: BlobStore, canonical_path: str
) -> bytes:
    """The converted copy, which has no checksum of its own."""
    canonical = blob_store.read_bytes(canonical_path)
    lines = csv.reader(io.StringIO(canonical.decode("utf-8")))
    next(lines, None)
    rows = sum(any(cell.strip() for cell in line) for line in lines)  # As counted at landing.
    # Every converter ends the last line and closes its quotes, so a file cut
    # inside its last row shows too.
    cut = not canonical.endswith(b"\n") or canonical.count(b'"') % 2
    if cut or rows != run.row_count:
        raise ValueError(f"the converted copy of import {run.run_id} is not whole")
    return canonical
