"""``check-stored-files``: yes or no per import that counts, and no contents."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest

from apps.worker.main import main
from packages.domains.finance.pipelines.op_account_export import convert_op_export
from packages.storage.change_record import ChangeRequest
from packages.storage.run_metadata import IngestionRunCreate, IngestionRunStatus
from packages.storage.runtime import build_blob_store, build_run_metadata_store
from tests.test_overlapping_file_kinds import op_export, plain
from tests.test_worker_backup_restore import _settings

HEADER = ("booked_at", "account_id", "counterparty_name", "amount", "currency", "description")


def _check(settings) -> tuple[int, dict, str]:
    out, err = io.StringIO(), io.StringIO()
    code = main(["check-stored-files"], stdout=out, stderr=err, settings=settings)
    return code, json.loads(out.getvalue()), out.getvalue() + err.getvalue()


def _files(root: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in (root / "landing").rglob("*") if p.is_file()}


def _store(settings, run_id: str, source: bytes, *, header=HEADER, canonical: bytes | None = None, rows: int = 1):
    """As an earlier release stored it, with none of today's checks."""
    blobs = build_blob_store(settings)
    manifest: dict = {}
    if canonical is not None:
        manifest["canonical_path"] = blobs.write_bytes(f"x/{run_id}/canonical.csv", canonical)
    runs = build_run_metadata_store(settings)
    return runs.create_run(
        IngestionRunCreate(
            run_id=run_id,
            source_name="test",
            dataset_name="account_transactions",
            file_name=f"{run_id}.csv",
            raw_path=blobs.write_bytes(f"x/{run_id}/{run_id}.csv", source),
            manifest_path=blobs.write_bytes(
                f"x/{run_id}/manifest.json", json.dumps(manifest).encode()
            ),
            sha256=hashlib.sha256(source).hexdigest(),
            row_count=rows,
            header=header,
            status=IngestionRunStatus.LANDED,
            passed=True,
        )
    )


def test_intact_files_pass_and_nothing_is_written(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _store(settings, "plain", plain("2026-01-05"))
    export = op_export("2026-02-05")
    copy = convert_op_export(export, account_id="Demo").canonical_bytes
    _store(settings, "export", export, canonical=copy)
    _store(settings, "loan", b"loan_id\nL1\n", header=("loan_id",))
    _store(settings, "mapped", b"id\n1\n", header=("loan_id",), canonical=b"loan_id\nL1\n")
    before = _files(tmp_path)
    code, result, _ = _check(settings)
    assert (code, result["status"], result["imports_checked"]) == (0, "ok", 4)
    assert _files(tmp_path) == before


@pytest.mark.parametrize(
    ("damage", "said"),
    [
        ("original gone", {"original_whole": False, "stored_files_whole": False}),
        ("original changed", {"original_whole": False, "stored_files_whole": False}),
        ("manifest damaged", {"original_whole": True, "stored_files_whole": False}),
        ("manifest gone", {"original_whole": True, "stored_files_whole": False}),
        ("nan", {"original_whole": True, "amounts_and_dates_valid": False}),
        ("too large", {"original_whole": True, "amounts_and_dates_valid": False}),
    ],
)
def test_a_damaged_import_is_named_without_its_contents(
    tmp_path: Path, damage: str, said: dict[str, bool]
) -> None:
    settings = _settings(tmp_path)
    _store(settings, "good", plain("2026-01-05"))
    source = plain("2026-02-05")
    if damage in ("nan", "too large"):
        source = source.replace(b"-7.00", b"NaN" if damage == "nan" else b"1e30")
    run = _store(settings, "bad", source)
    if damage == "original gone":
        Path(run.raw_path).unlink()
    elif damage == "original changed":
        Path(run.raw_path).write_bytes(source.replace(b"-7.00", b"-8.00"))
    elif damage == "manifest gone":
        Path(run.manifest_path).unlink()
    elif damage == "manifest damaged":
        Path(run.manifest_path).write_bytes(b"[" * 200_000)
    code, result, printed = _check(settings)
    assert (code, result["imports_failed"]) == (1, ["bad"])
    entry = next(e for e in result["imports"] if e["run_id"] == "bad")
    assert {key: entry[key] for key in said} == said
    for secret in ("Plain Shop", "-7.00", "bad.csv", "2026-02-05"):
        assert secret not in printed


def test_an_import_taken_back_is_not_checked(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    run = _store(settings, "bad", plain("2026-01-05"))
    Path(run.raw_path).unlink()
    assert _check(settings)[0] == 1
    build_run_metadata_store(settings).record_change(
        ChangeRequest(target_kind="import", target_id="bad", value={"in_force": False}, actor="t", request_id="r1")
    )
    assert _check(settings)[0] == 0


@pytest.mark.parametrize(
    ("copy", "failed", "differs"),
    [
        (lambda good: good, False, False),
        (lambda good: b"", True, False),
        (lambda good: good.splitlines(keepends=True)[0], True, False),
        (lambda good: b"".join(good.splitlines(keepends=True)[:-1]), True, False),
        (lambda good: good.replace(b"-1.00", b"-2.00", 1), False, True),
        (lambda good: good.replace(b"Example Cafe", b"Example\rCafe", 1), True, False),
    ],
    ids=["good", "empty", "header only", "cut", "amount changed", "stray return"],
)
def test_the_converted_copy_of_an_export_is_checked(
    tmp_path: Path, copy, failed: bool, differs: bool
) -> None:
    settings = _settings(tmp_path)
    source = op_export("2026-02-05", "2026-02-06")
    good = convert_op_export(source, account_id="Demo").canonical_bytes
    assert copy(good) != good or not (failed or differs)
    _store(settings, "export", source, canonical=copy(good), rows=2)
    _store(settings, "other", plain("2026-01-05"))
    code, result, _ = _check(settings)
    assert result["imports_failed"] == (["export"] if failed else [])
    assert result["imports_converted_differently"] == (["export"] if differs else [])
    assert (code, result["imports_checked"]) == (int(failed or differs), 2)


@pytest.mark.parametrize("kind", ["loan", "mapped loan"])
def test_other_files_must_be_whole_too(tmp_path: Path, kind: str) -> None:
    settings = _settings(tmp_path)
    copy = b"loan_id\nL1\nL2\n"
    mapped = kind == "mapped loan"
    source = b"id\n1\n2\n" if mapped else copy
    run = _store(
        settings, "loan", source, header=("loan_id",), canonical=copy if mapped else None, rows=2
    )
    assert _check(settings)[0] == 0
    cut = tmp_path / "landing" / "x" / "loan" / "canonical.csv" if mapped else Path(run.raw_path)
    cut.write_bytes(copy[:-3])
    code, result, _ = _check(settings)
    assert (code, result["imports_failed"]) == (1, ["loan"])


def test_an_export_of_which_only_the_copy_is_left_is_listed_but_does_not_fail(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    source = op_export("2026-02-05")
    copy = convert_op_export(source, account_id="Demo").canonical_bytes
    run = _store(settings, "export", source, canonical=copy)
    Path(run.raw_path).unlink()
    code, result, printed = _check(settings)
    assert (code, result["status"], result["imports_without_original"]) == (0, "ok", ["export"])
    assert "Only the converted copy" in printed
