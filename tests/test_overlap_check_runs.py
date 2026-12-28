"""The overlap check reads each stored run once and lets saved runs finish."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.pipelines.transformation_service import TransformationService
from packages.storage.blob import FilesystemBlobStore
from packages.storage.duckdb_store import WarehouseBusyError
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_overlapping_file_kinds import SOURCE, Api, plain
from tests.test_saved_uploads import _facts, _fail_once


def test_a_stored_run_is_read_once_not_on_every_upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads: list[str] = []
    original = FilesystemBlobStore.read_bytes

    def counting(store: FilesystemBlobStore, locator: str) -> bytes:
        reads.append(locator)
        return original(store, locator)

    monkeypatch.setattr(FilesystemBlobStore, "read_bytes", counting)
    service = AccountTransactionService(
        tmp_path / "landing", RunMetadataRepository(tmp_path / "runs.db")
    )
    for day in ("2026-02-01", "2026-02-02", "2026-02-03", "2026-02-04"):
        assert service.ingest_bytes(source_bytes=plain(day), file_name="p.csv").passed

    manifests = [locator for locator in reads if locator.endswith("manifest.json")]
    assert len(manifests) == len(set(manifests)) == 3


def test_a_damaged_index_is_rebuilt(tmp_path: Path) -> None:
    api = Api(tmp_path)
    assert api.op().status_code == 201
    assert api.plain("upload", plain("2026-02-01")).status_code == 201
    index = tmp_path / "landing" / "account_transactions" / "booked-rows.json"
    index.write_bytes(b"{")

    assert api.plain("upload", plain(same="Cafe Example Oy")).status_code == 409


@pytest.mark.parametrize("kind", ["op", "plain"])
@pytest.mark.parametrize("finish", ["repeat", "retry"])
def test_a_saved_account_run_is_not_refused_by_its_own_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str, finish: str
) -> None:
    api = Api(tmp_path)
    _fail_once(
        monkeypatch,
        TransformationService,
        "load_transactions",
        WarehouseBusyError("warehouse.duckdb", 4, RuntimeError("locked")),
    )
    source = SOURCE if kind == "op" else plain("2026-01-05")

    def send():
        return api.op(source) if kind == "op" else api.plain("upload", source)

    run_id = send().json()["run"]["run_id"]
    assert _facts(api.install) == 0

    again = send() if finish == "repeat" else api.client.post(f"/runs/{run_id}/retry")

    assert again.status_code == 201, again.text
    assert again.json()["run"]["run_id"] == run_id
    assert _facts(api.install) == (5 if kind == "op" else 1)
