"""Every check that asks "is this already imported" ignores a taken-back import."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.pipelines.runs_in_force import IMPORT
from packages.pipelines.transformation_service import TransformationService
from packages.storage.change_record import ChangeRequest
from packages.storage.duckdb_store import WarehouseBusyError
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_overlapping_file_kinds import SOURCE, Api, plain
from tests.test_saved_uploads import _fail_once


def take_out(api: Api, run_id: str) -> None:
    runs = RunMetadataRepository(api.root / "runs.db")
    [landed] = runs.list_changes(IMPORT, run_id)
    runs.record_change(
        ChangeRequest(
            IMPORT, run_id, {"in_force": False}, "ada", f"out-{run_id}", prior_seq=landed.seq
        )
    )


def test_duplicate_file(tmp_path: Path) -> None:
    api = Api(tmp_path)
    first = api.plain("upload", plain("2026-02-01")).json()["run"]["run_id"]
    assert api.plain("upload", plain("2026-02-01")).status_code == 409
    take_out(api, first)
    assert api.plain("upload", plain("2026-02-01")).status_code == 201


def test_overlapping_period_and_other_account(tmp_path: Path) -> None:
    api = Api(tmp_path)
    first = api.op().json()["run"]["run_id"]
    assert api.plain("upload", plain(same="Cafe Example Oy")).status_code == 409
    assert api.op(SOURCE, account="Other").status_code == 400
    take_out(api, first)
    assert api.plain("upload", plain("2026-01-05", account="Third")).status_code == 201
    assert api.op(SOURCE, account="Other").status_code == 201


def test_a_reupload_that_did_not_finish_can_be_finished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Api(tmp_path)
    first = api.plain("upload", plain("2026-02-01")).json()["run"]["run_id"]
    take_out(api, first)
    _fail_once(
        monkeypatch,
        TransformationService,
        "load_transactions",
        WarehouseBusyError("warehouse.duckdb", 4, RuntimeError("locked")),
    )
    second = api.plain("upload", plain("2026-02-01")).json()["run"]["run_id"]
    waiting = {
        run["run_id"]
        for run in api.client.get("/runs").json()["runs"]
        if run["awaiting_reports"]
    }
    # The taken-back import neither waits nor makes the new one look arrived.
    assert waiting == {second}
    again = api.plain("upload", plain("2026-02-01"))
    assert (again.status_code, again.json()["run"]["run_id"]) == (201, second)
