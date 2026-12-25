"""Moving uploads from an S3 bucket to the folder store."""
from __future__ import annotations

import io
import json
from pathlib import Path

import boto3
import pytest

from apps.worker.main import main
from packages.pipelines.csv_validation import ColumnContract, ColumnType, DatasetContract
from packages.shared.settings import AppSettings
from packages.storage.landing_service import LandingService
from packages.storage.run_metadata import RunMetadataRepository
from packages.storage.runtime import build_blob_store
from packages.storage.s3_blob import S3BlobStore
from packages.storage.s3_file_move import copied_path

CONTRACT = DatasetContract(
    dataset_name="account_transactions",
    columns=(ColumnContract("booked_at", ColumnType.DATE),),
)
CONTENT = b"booked_at\n2026-01-02\n"


class _FakeS3:
    def __init__(self, objects: dict[str, bytes]) -> None:
        self.objects = objects

    def head_bucket(self, **_: str) -> None:
        return None

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> None:
        self.objects[Key] = Body

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, io.BytesIO]:
        return {"Body": io.BytesIO(self.objects[Key])}

    def get_paginator(self, _: str) -> _FakeS3:
        return self

    def paginate(self, *, Bucket: str) -> list[dict[str, list[dict[str, str]]]]:
        # One key a page: the copy must read every page.
        return [{"Contents": [{"Key": key}]} for key in sorted(self.objects)] + [{}]


@pytest.fixture
def moved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    bucket = _FakeS3({})
    monkeypatch.setattr(boto3, "client", lambda *_, **__: bucket)
    settings = AppSettings.from_env(
        {
            "HOMELAB_ANALYTICS_DATA_DIR": str(tmp_path),
            "HOMELAB_ANALYTICS_BLOB_BACKEND": "filesystem",
            "HOMELAB_ANALYTICS_S3_BUCKET": "homelab-landing",
        }
    )
    runs = RunMetadataRepository(settings.resolved_config_database_path)
    run = LandingService(
        S3BlobStore(bucket="homelab-landing", prefix="bronze"), runs
    ).ingest_csv_bytes(CONTENT, "tili ä (1).csv", "test", CONTRACT)
    return settings, bucket, run


def _copy(settings: AppSettings) -> tuple[int, dict]:
    output = io.StringIO()
    code = main(["copy-s3-files"], stdout=output, stderr=io.StringIO(), settings=settings)
    return code, json.loads(output.getvalue())["copy_s3_files"]


def test_every_file_is_readable_from_the_folder_after_the_copy(moved) -> None:
    settings, bucket, run = moved
    before = dict(bucket.objects)

    code, receipt = _copy(settings)

    assert (code, receipt["files_copied"], receipt["imports_checked"]) == (0, 2, 1)
    bucket.objects.clear()
    store = build_blob_store(settings)
    assert store.read_bytes(run.raw_path) == CONTENT
    assert json.loads(store.read_bytes(run.manifest_path))["run_id"] == run.run_id
    bucket.objects.update(before)
    code, receipt = _copy(settings)
    assert (code, receipt["files_copied"], receipt["files_already_there"]) == (0, 0, 2)


def test_the_rewritten_index_does_not_stop_a_second_copy(moved) -> None:
    """The app rewrites this one object with every import and can rebuild it."""
    settings, bucket, _ = moved
    key = "bronze/account_transactions/booked-rows.json"
    bucket.objects[key] = b"{}"
    assert _copy(settings)[0] == 0
    # Back on the old example, two more uploads.
    bucket.objects[key] = b'{"x": 1}'
    store = S3BlobStore(bucket="homelab-landing", prefix="bronze")
    for name in ("a.csv", "b.csv"):
        LandingService(store, RunMetadataRepository(settings.resolved_config_database_path)
        ).ingest_csv_bytes(CONTENT + name.encode(), name, "test", CONTRACT)

    code, receipt = _copy(settings)

    assert (code, receipt["status"], receipt["imports_checked"]) == (0, "complete", 3)
    assert not list(settings.landing_root.rglob("booked-rows.json"))


@pytest.mark.parametrize("name", ["x" * 219 + ".csv", "ä" * 219 + ".csv"])
def test_long_file_names_are_copied(moved, name: str) -> None:
    settings, bucket, _ = moved
    locator = S3BlobStore(bucket="homelab-landing", prefix="bronze").write_bytes(name, b"long")

    assert _copy(settings)[0] == 0
    assert build_blob_store(settings).read_bytes(locator) == b"long"


def test_a_file_missing_from_the_bucket_is_reported(moved) -> None:
    settings, bucket, run = moved
    del bucket.objects[run.raw_path.removeprefix("s3://homelab-landing/")]

    code, receipt = _copy(settings)

    assert code == 1
    assert receipt["status"] == "incomplete"
    assert run.run_id in receipt["problems"][0]


def test_a_changed_file_is_reported_and_not_replaced(moved) -> None:
    settings, bucket, run = moved
    _copy(settings)
    bucket.objects[run.raw_path.removeprefix("s3://homelab-landing/")] = b"other"

    code, receipt = _copy(settings)

    assert code == 1
    assert "other content" in receipt["problems"][0]
    assert build_blob_store(settings).read_bytes(run.raw_path) == CONTENT


@pytest.mark.parametrize(
    "locator", ["s3://bucket", "s3://bucket/../../etc/passwd", "s3://bucket//a", "s3://bucket/a/"]
)
def test_keys_that_would_leave_the_folder_are_refused(locator: str) -> None:
    with pytest.raises(ValueError, match="Cannot keep"):
        copied_path(locator)
