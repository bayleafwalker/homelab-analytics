"""Keep uploads readable after moving from an S3 bucket to the local folder.

Every import records where its files are: ``s3://<bucket>/<key>`` for uploads
made while the S3 backend was in use. Those records are never rewritten.
Instead the files are copied to ``<landing_root>/s3-files/<bucket>/<key>`` and
the folder store looks there for ``s3://`` locations. Nothing is deleted from
the bucket, so switching the backend back to S3 undoes the move for every file
uploaded before it.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any

import boto3
from botocore.config import Config

from packages.pipelines.account_overlap import INDEX_PATH
from packages.storage.blob import FilesystemBlobStore
from packages.storage.run_metadata import RunMetadataStore

S3_FILES_DIR = "s3-files"
_SCHEME = "s3://"
_LONGEST_NAME = 255


class FolderBlobStore(FilesystemBlobStore):
    """The folder store, also reading files copied out of an S3 bucket."""

    def path_of(self, locator: str) -> Path:
        if locator.startswith(_SCHEME):
            return self.root / copied_path(locator)
        return Path(locator)

    def read_bytes(self, locator: str) -> bytes:
        return super().read_bytes(str(self.path_of(locator)))


def copied_path(locator: str) -> str:
    """Where the copy of an ``s3://bucket/key`` file is, below the landing root."""
    path = locator.removeprefix(_SCHEME)
    parts = path.split("/")
    # Anything a file system would resolve differently could leave the folder
    # or make two keys share one file.
    if len(parts) < 2 or any(part in {"", ".", ".."} for part in parts):
        raise ValueError(f"Cannot keep {locator!r} as a file.")
    return str(PurePosixPath(S3_FILES_DIR, *(_file_name(part) for part in parts)))


def _file_name(part: str) -> str:
    """S3 allows longer names than file systems do; the import keeps the full one."""
    if len(part.encode("utf-8")) <= _LONGEST_NAME:
        return part
    return f"{hashlib.sha256(part.encode('utf-8')).hexdigest()}{PurePosixPath(part).suffix[:16]}"


def copy_s3_files(
    *,
    bucket: str,
    landing_root: Path,
    runs: RunMetadataStore,
    endpoint_url: str | None,
    region_name: str,
    access_key_id: str | None,
    secret_access_key: str | None,
) -> dict[str, Any]:
    """Copy the whole bucket, then check every recorded import against the copy.

    Safe to repeat: a file already copied with the same content is left alone.
    A different file at the same place is reported, never replaced.
    """
    client = boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        region_name=region_name,
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        config=Config(s3={"addressing_style": "path"}),
    )
    store = FolderBlobStore(landing_root)
    copied = already_there = 0
    problems: list[str] = []
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            if f"/{item['Key']}".endswith(f"/{INDEX_PATH}"):
                # The one object the app rewrites; it builds a new one here.
                continue
            locator = f"{_SCHEME}{bucket}/{item['Key']}"
            try:
                relative_path = copied_path(locator)
                content = client.get_object(Bucket=bucket, Key=item["Key"])["Body"].read()
                target = landing_root / relative_path
                if not target.exists():
                    store.write_bytes(relative_path, content)
                    copied += 1
                elif target.read_bytes() == content:
                    already_there += 1
                else:
                    problems.append(f"{target} already exists with other content.")
            except (OSError, ValueError) as exc:
                problems.append(f"{locator}: {exc}")

    checked = 0
    for run in runs.list_runs():
        if not run.manifest_path.startswith(_SCHEME):
            continue
        checked += 1
        try:
            if hashlib.sha256(store.read_bytes(run.raw_path)).hexdigest() != run.sha256:
                problems.append(f"Import {run.run_id}: {run.file_name} differs from the upload.")
            manifest = json.loads(store.read_bytes(run.manifest_path))
            if manifest.get("canonical_path"):
                store.read_bytes(manifest["canonical_path"])
        except (OSError, ValueError) as exc:
            problems.append(f"Import {run.run_id}: {exc}")
    return {
        "status": "incomplete" if problems else "complete",
        "bucket": bucket,
        "folder": str(landing_root / S3_FILES_DIR / bucket),
        "files_copied": copied,
        "files_already_there": already_there,
        "imports_checked": checked,
        "problems": problems,
    }
