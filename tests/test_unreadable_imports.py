"""A stored file that cannot be read is refused as that, not as a duplicate."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from packages.pipelines.account_overlap import INDEX_PATH, read_stored_files
from packages.pipelines.transformation_service import TransformationService
from packages.storage.blob import FilesystemBlobStore
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_overlap_review_findings import _others_still_work, _send
from tests.test_overlapping_file_kinds import Api, op_export, plain


def _run(api: Api, run_id: str) -> dict:
    return api.client.get(f"/runs/{run_id}").json()["run"]


@pytest.mark.parametrize("route", ["direct", "configured", "op"])
def test_an_upload_beside_an_unreadable_import_is_marked(tmp_path: Path, route: str) -> None:
    api = Api(tmp_path)
    lost = _send(api, "direct", "m05.csv", plain("2026-02-01")).json()["run"]
    assert _run(api, lost["run_id"])["file_unreadable"] is False
    Path(lost["raw_path"]).unlink()

    if route == "op":
        response = api.op(op_export("2026-05-01"))
    else:
        response = _send(api, route, "later.csv", plain("2026-04-01"))

    body = response.json()
    refused = body.get("run", body)
    assert response.status_code == 400
    assert refused["blocked_reason"] == "unreadable"
    assert refused["blocked_by_run_id"] == lost["run_id"]
    if "run" in body:
        assert [issue["code"] for issue in refused["issues"]] == ["unreadable_import"]
        assert _run(api, refused["run_id"])["blocked_reason"] == "unreadable"
    assert _run(api, lost["run_id"])["file_unreadable"] is True


def test_duplicates_and_overlaps_are_not_marked_unreadable(tmp_path: Path) -> None:
    api = Api(tmp_path)
    _send(api, "direct", "m05.csv", plain("2026-02-01"))
    duplicate = _send(api, "direct", "again.csv", plain("2026-02-01")).json()["run"]
    overlap = api.op(op_export("2026-02-01")).json()
    for refused in (duplicate, overlap):
        assert refused["blocked_by_run_id"]
        assert refused.get("blocked_reason") is None
    assert _run(api, duplicate["run_id"])["blocked_reason"] is None


@pytest.mark.parametrize("lost", ["raw_path", "manifest_path"])
def test_bringing_back_without_the_file_says_so_without_a_path(tmp_path: Path, lost: str) -> None:
    api = Api(tmp_path)
    run = _send(api, "direct", "m08.csv", plain("2026-02-01")).json()["run"]
    url = f"/runs/{run['run_id']}"
    assert api.client.post(f"{url}/take-back", json={}).status_code == 200
    kept = Path(run[lost]).read_bytes()
    Path(run[lost]).unlink()

    for response in (api.client.get(f"{url}/bring-back"), api.client.post(f"{url}/bring-back", json={})):
        assert response.status_code == 400, response.text
        body = response.json()
        assert body["blocked_reason"] == "unreadable"
        assert "blocked_by_run_id" not in body
        what = "original upload" if lost == "raw_path" else "stored file"
        assert f"the {what} of m08.csv" in body["detail"] and "can't be read" in body["detail"]
        assert str(tmp_path) not in response.text and "landing" not in response.text
    described = _run(api, run["run_id"])
    assert described["taken_back"] and described["file_unreadable"]

    Path(run[lost]).write_bytes(kept)
    assert api.client.post(f"{url}/bring-back", json={}).status_code == 200


def _stored_by_an_old_release(api: Api, monkeypatch: pytest.MonkeyPatch, amount: str) -> dict:
    """Up to 0.2.5 such a file was landed as valid; booking it then failed."""
    assert _send(api, "direct", "good.csv", plain("2026-01-05")).status_code == 201
    source = plain("2026-02-01").replace(b"-7.00", amount.encode())
    with monkeypatch.context() as patched:
        patched.setattr("packages.storage.landing_service.unbookable_reason", lambda _: None)
        assert _send(api, "direct", "old.csv", source).status_code in (400, 500)
    runs = api.client.get("/runs").json()["runs"]
    [run] = [run for run in runs if run["file_name"] == "old.csv"]
    assert run["passed"]
    return run


def test_an_old_import_with_nan_is_named_and_can_be_taken_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Api(tmp_path)
    old = _stored_by_an_old_release(api, monkeypatch, "NaN")
    before = api.state()
    with api.install.client() as api.client:  # The new release starts.
        for response in (
            _send(api, "direct", "later.csv", plain("2026-04-01")),
            _send(api, "configured", "later.csv", plain("2026-02-01")),
            api.op(op_export("2026-02-01")),
        ):
            assert response.status_code == 400, response.text
            refused = response.json().get("run", response.json())
            assert refused["blocked_reason"] == "unreadable"
            assert refused["blocked_by_run_id"] == old["run_id"]
            assert "old.csv" in response.text
        assert api.state() == before

        taken = api.client.post(f"/runs/{old['run_id']}/take-back", json={})
        assert taken.status_code == 200, taken.text
        _others_still_work(api)


def test_an_old_import_with_an_infinite_amount_still_counts_for_overlaps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = Api(tmp_path)
    old = _stored_by_an_old_release(api, monkeypatch, "Infinity")
    with api.install.client() as api.client:
        overlap = api.op(op_export("2026-02-01"))
        assert overlap.status_code == 400, overlap.text
        assert overlap.json()["blocked_by_run_id"] == old["run_id"]
        assert "blocked_reason" not in overlap.json()
        _others_still_work(api)


DAMAGE = {
    "emptied": lambda whole: b"",
    "header only": lambda whole: whole.splitlines(keepends=True)[0],
    "last row lost": lambda whole: b"".join(whole.splitlines(keepends=True)[:-1]),
    "cut inside the last row": lambda whole: whole[:-4],
}
DAYS = ("2026-01-02", "2026-01-15")


def _import(api: Api, kind: str) -> dict:
    if kind == "op":
        response = api.op(op_export(*DAYS))
    else:
        response = _send(api, kind, "kept.csv", plain(*DAYS))
    assert response.status_code == 201, response.text
    return response.json()["run"]


def _booked_file(run: dict) -> Path:
    manifest = json.loads(Path(run["manifest_path"]).read_text())
    return Path(manifest["canonical_path"] or manifest["raw_path"])


def _lose_the_index(api: Api) -> None:
    (api.root / "landing" / INDEX_PATH).unlink(missing_ok=True)


@pytest.mark.parametrize("damage", DAMAGE)
@pytest.mark.parametrize("kind", ["direct", "configured", "op"])
def test_a_cut_off_stored_file_is_unreadable_for_an_upload(
    tmp_path: Path, kind: str, damage: str
) -> None:
    """It still parses, with fewer rows, so an overlapping file would be let in."""
    api = Api(tmp_path)
    run = _import(api, kind)
    file = _booked_file(run)
    whole = file.read_bytes()
    file.write_bytes(DAMAGE[damage](whole))
    _lose_the_index(api)
    before = api.state()

    def overlapping():
        if kind == "op":
            return _send(api, "direct", "plain.csv", plain(DAYS[1]))
        return api.op(op_export(*DAYS))

    for _ in range(2):  # What the first check wrote must not hide it.
        response = overlapping()
        assert response.status_code == 400, response.text
        refused = response.json().get("run", response.json())
        assert refused["blocked_reason"] == "unreadable"
        assert refused["blocked_by_run_id"] == run["run_id"]
        assert run["file_name"] in response.text
        assert api.state() == before
    assert _run(api, run["run_id"])["file_unreadable"] is True

    file.write_bytes(whole)
    response = overlapping()
    refused = response.json().get("run", response.json())
    assert response.status_code == 400 and refused.get("blocked_reason") is None
    _others_still_work(api)


@pytest.mark.parametrize("damage", DAMAGE)
@pytest.mark.parametrize("kind", ["direct", "configured", "op"])
def test_a_cut_off_stored_file_is_not_brought_back(
    tmp_path: Path, kind: str, damage: str
) -> None:
    """Also with the index in place, which does not hold a taken-back import."""
    api = Api(tmp_path)
    run = _import(api, kind)
    url = f"/runs/{run['run_id']}"
    assert api.client.post(f"{url}/take-back", json={}).status_code == 200
    _others_still_work(api)
    assert (api.root / "landing" / INDEX_PATH).is_file()
    file = _booked_file(run)
    whole = file.read_bytes()
    file.write_bytes(DAMAGE[damage](whole))
    before = api.state()

    for send in (api.client.get, lambda path: api.client.post(path, json={})):
        response = send(f"{url}/bring-back")
        assert response.status_code == 400, response.text
        assert response.json()["blocked_reason"] == "unreadable"
        assert run["file_name"] in response.json()["detail"]
    assert api.state() == before

    file.write_bytes(whole)
    assert api.client.post(f"{url}/bring-back", json={}).status_code == 200


def test_an_emptied_original_beside_a_whole_copy_is_unreadable(tmp_path: Path) -> None:
    """An emptied export looks like a plain file, which would switch the check off."""
    api = Api(tmp_path)
    run = _import(api, "op")
    Path(run["raw_path"]).write_bytes(b"")
    _lose_the_index(api)
    response = _send(api, "direct", "plain.csv", plain(DAYS[1]))
    assert response.status_code == 400, response.text
    assert response.json()["run"]["blocked_reason"] == "unreadable"


def test_an_export_whose_original_is_gone_still_counts_by_its_whole_copy(tmp_path: Path) -> None:
    api = Api(tmp_path)
    run = _import(api, "op")
    Path(run["raw_path"]).unlink()
    _lose_the_index(api)
    overlap = _send(api, "direct", "plain.csv", plain(DAYS[1])).json()["run"]
    assert overlap["blocked_by_run_id"] == run["run_id"]
    assert overlap["blocked_reason"] is None
    _others_still_work(api)
    # The copy is all there is, so it must be whole.
    copy = _booked_file(run)
    copy.write_bytes(DAMAGE["last row lost"](copy.read_bytes()))
    _lose_the_index(api)
    refused = _send(api, "direct", "plain.csv", plain(DAYS[1])).json()["run"]
    assert refused["blocked_reason"] == "unreadable"


def test_a_copy_cut_at_a_line_break_inside_a_text_is_unreadable(tmp_path: Path) -> None:
    api = Api(tmp_path)
    source = plain(DAYS[1]).replace(b"plain row", b'"two\nlines"')
    response = _send(api, "configured", "kept.csv", source)
    assert response.status_code == 201, response.text
    copy = _booked_file(response.json()["run"])
    copy.write_bytes(copy.read_bytes().removesuffix(b'lines"\n'))
    _lose_the_index(api)
    refused = _send(api, "direct", "later.csv", plain("2026-04-01")).json()["run"]
    assert refused["blocked_reason"] == "unreadable"


def test_a_mapped_file_without_its_original_is_not_guessed_to_be_an_export(
    tmp_path: Path,
) -> None:
    """Its bank's own references would make it look like one."""
    api = Api(tmp_path)
    run = _import(api, "configured")
    copy = _booked_file(run)
    header, *rows = copy.read_text().splitlines()
    mapped = [f"{header},provider_transaction_ref", *(f"{r},REF{n}" for n, r in enumerate(rows))]
    copy.write_text("\n".join(mapped) + "\n")
    Path(run["raw_path"]).unlink()
    _lose_the_index(api)
    response = api.op(op_export(*DAYS))
    assert response.status_code == 400, response.text
    assert response.json()["blocked_reason"] == "unreadable"
    assert "the original upload of" in response.json()["detail"]  # The copy is still there.


def test_an_import_without_a_recorded_checksum_does_not_block(tmp_path: Path) -> None:
    """No release stored one like this; there is nothing to compare, so it is read as it is."""
    api = Api(tmp_path)
    recorded = _import(api, "direct")
    run = RunMetadataRepository(tmp_path / "runs.db").get_run(
        recorded["run_id"]
    )
    store = FilesystemBlobStore(tmp_path / "landing")
    assert len(read_stored_files(replace(run, sha256=""), store).rows) == 2


@pytest.mark.parametrize("damage", DAMAGE)
@pytest.mark.parametrize("kind", ["direct", "configured", "op"])
def test_a_saved_upload_is_not_finished_from_a_cut_off_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str, damage: str
) -> None:
    api = Api(tmp_path)
    assert _send(api, "direct", "good.csv", plain("2025-12-01")).status_code == 201
    with monkeypatch.context() as patched:

        def stop(*args, **kwargs):
            raise RuntimeError("stopped after saving")

        patched.setattr(TransformationService, "load_transactions", stop)
        with pytest.raises(AssertionError):
            _import(api, kind)
    [run] = [
        run for run in api.client.get("/runs").json()["runs"] if run["file_name"] != "good.csv"
    ]
    assert _run(api, run["run_id"])["awaiting_reports"] is True
    file = _booked_file(run)
    whole = file.read_bytes()
    file.write_bytes(DAMAGE[damage](whole))
    before = api.state()
    response = api.client.post(f"/runs/{run['run_id']}/retry")
    assert response.status_code == 400, response.text
    assert response.json()["blocked_reason"] == "unreadable"
    assert run["file_name"] in response.json()["detail"]
    assert api.state() == before
    file.write_bytes(whole)
    assert api.client.post(f"/runs/{run['run_id']}/retry").status_code == 201
    assert _run(api, run["run_id"])["awaiting_reports"] is False
