"""A stored file that cannot be read is refused as that, not as a duplicate."""

from __future__ import annotations

from pathlib import Path

import pytest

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
        assert "m08.csv" in body["detail"] and "can't be read" in body["detail"]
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
        assert _send(api, "direct", "old.csv", source).status_code == 500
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
