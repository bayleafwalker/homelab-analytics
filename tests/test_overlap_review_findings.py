"""Unbookable files, ref-carrying plain files, concurrency and a bad index."""

from __future__ import annotations

import io
import json
import multiprocessing
import time
from pathlib import Path

import openpyxl
import pytest

from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_overlapping_file_kinds import (
    ACCOUNT,
    ASSET_ID,
    SOURCE,
    Api,
    assert_held,
    op_export,
    plain,
)
from tests.test_saved_uploads import _facts


def _xlsx(source: bytes) -> bytes:
    workbook = openpyxl.Workbook()
    for line in source.decode().splitlines():
        workbook.active.append([cell.strip('"') for cell in line.split(",")])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def assert_refused(api: Api, send) -> None:
    before = api.state()
    response = send()
    assert 400 <= response.status_code < 500, response.text
    assert api.state() == before


def _send(api: Api, route: str, name: str, source: bytes):
    files = {"file": (name, source, "text/csv")}
    if route == "configured":
        return api.client.post(
            "/ingest/configured-csv", data={"source_asset_id": ASSET_ID}, files=files
        )
    return api.client.post("/ingest/account-transactions", files=files)


def _others_still_work(api: Api) -> None:
    for route, day in (("direct", "2026-04-01"), ("configured", "2026-04-02")):
        response = _send(api, route, "later.csv", plain(day))
        assert response.status_code == 201, response.text
    response = api.op(op_export("2026-05-01"))
    assert response.status_code == 201, response.text


@pytest.mark.parametrize("route", ["direct", "configured"])
def test_trailing_blank_rows_import(tmp_path: Path, route: str) -> None:
    api = Api(tmp_path)
    response = _send(api, route, "p.csv", plain("2026-02-01") + b",,,,,\n,,,,,\n")
    assert response.status_code == 201, response.text
    assert _facts(api.install) == 1
    _others_still_work(api)


@pytest.mark.parametrize(
    ("name", "source"),
    [
        ("p.xlsx", _xlsx(plain("2026-02-01"))),
        ("p.csv", plain("2026-02-01").replace(b"-7.00", b"NaN")),
        ("p.csv", plain("2026-02-01").replace(b"-7.00", b"1e30")),
    ],
    ids=["xlsx-direct", "nan", "too-large"],
)
def test_a_file_that_cannot_be_booked_is_rejected_at_landing(
    tmp_path: Path, name: str, source: bytes
) -> None:
    api = Api(tmp_path)
    response = _send(api, "direct", name, source)
    assert response.status_code == 400, response.text
    assert not response.json()["run"]["passed"], response.text
    _others_still_work(api)


def test_an_xlsx_still_imports_where_it_did(tmp_path: Path) -> None:
    api = Api(tmp_path)
    response = _send(api, "configured", "p.xlsx", _xlsx(plain("2026-02-01")))
    assert response.status_code == 201, response.text
    assert _facts(api.install) == 1


@pytest.mark.parametrize("damage", ["unreadable-raw", "missing-raw", "missing-manifest"])
def test_an_unreadable_stored_run_refuses_account_uploads_until_resolved(
    tmp_path: Path, damage: str
) -> None:
    """Without its rows nobody can tell whether a file would count twice."""
    api = Api(tmp_path)
    run = _send(api, "direct", "p.csv", plain("2026-02-01")).json()["run"]
    kept = {path: Path(run[path]).read_bytes() for path in ("raw_path", "manifest_path")}
    if damage == "unreadable-raw":
        Path(run["raw_path"]).write_bytes(b"PK\x03\x04\x97")
    elif damage == "missing-raw":
        Path(run["raw_path"]).unlink()
    else:
        Path(run["manifest_path"]).unlink()

    before = api.state()
    for response in (
        _send(api, "direct", "later.csv", plain("2026-04-01")),
        _send(api, "configured", "later.csv", plain("2026-04-02")),
        api.op(op_export("2026-05-01")),
    ):
        assert response.status_code == 400, response.text
        for part in ("p.csv", "can't be read", "copy-s3-files", "take that import back"):
            assert part in response.text
        assert run["run_id"] in response.text
    assert api.state() == before

    # Either way out works.
    if damage == "missing-raw":
        for path, content in kept.items():
            Path(run[path]).write_bytes(content)
    else:
        taken = api.client.post(f"/runs/{run['run_id']}/take-back", json={})
        assert taken.status_code == 200, taken.text
        assert api.client.get("/reports/monthly-cashflow").json()["rows"] == []
    _others_still_work(api)


def test_bringing_back_beside_an_unreadable_import_is_refused(tmp_path: Path) -> None:
    api = Api(tmp_path)
    out = _send(api, "direct", "first.csv", plain("2026-02-01")).json()["run"]["run_id"]
    assert api.client.post(f"/runs/{out}/take-back", json={}).status_code == 200
    broken = _send(api, "direct", "second.csv", plain("2026-02-02")).json()["run"]
    Path(broken["raw_path"]).unlink()

    response = api.client.post(f"/runs/{out}/bring-back", json={})

    assert response.status_code in (400, 409), response.text
    assert "second.csv" in response.text and "can't be read" in response.text
    said = response.json().get("detail", response.text)
    assert "the original upload of second.csv" in said
    # Nothing is being uploaded here, so it must not be told to do that again.
    assert "upload" not in said.replace("the original upload of", "").lower()


def _with_refs(account: str, *rows: tuple[str, str]) -> bytes:
    lines = "".join(
        f"{day},{account},Example Cafe,-1.00,EUR,x,{ref}\n" for day, ref in rows
    )
    return (
        "booked_at,account_id,counterparty_name,amount,currency,description,"
        "provider_transaction_ref\n" + lines
    ).encode()


@pytest.mark.parametrize("route", ["direct", "configured"])
def test_a_plain_file_with_its_own_references_is_still_plain(
    tmp_path: Path, route: str
) -> None:
    api = Api(tmp_path / "op-first")
    assert api.op().status_code == 201
    source = plain(same="Example Cafe").replace(b"description", b"provider_transaction_ref")
    if route == "direct":  # The configured contract has no reference column.
        # Its reference is of another kind than the bank's: nobody knows but the person.
        assert_held(api, lambda: _send(api, route, "p.csv", source))
        api = Api(tmp_path / "plain-first")
        assert _send(api, route, "p.csv", source).status_code == 201
        assert_held(api, api.op)
    else:  # The bank has the purchase twice, this short file once.
        assert_held(api, lambda: _send(api, route, "p.csv", source))


@pytest.mark.parametrize("first", ["plain", "op"])
def test_a_genuine_reference_under_another_spelling_is_refused(
    tmp_path: Path, first: str
) -> None:
    api = Api(tmp_path)
    reference = "2026-01-02/SYN/X"
    other = _with_refs(ACCOUNT.lower(), ("2026-01-02", reference))
    export = op_export("2026-01-02")
    if first == "plain":
        assert _send(api, "direct", "p.csv", other).status_code == 201
        assert_refused(api, lambda: api.op(export))
    else:
        assert api.op(export).status_code == 201
        assert_refused(api, lambda: _send(api, "direct", "p.csv", other))


@pytest.mark.parametrize(
    "damaged",
    [b"[]", b'"x"', b"{RUN: []}", b"{RUN: {}}", b"{RUN: 5}", b'{RUN: {"op": true, "rows": []}}'],
)
def test_a_wrong_shaped_index_is_rebuilt(tmp_path: Path, damaged: bytes) -> None:
    api = Api(tmp_path)
    run_id = api.op().json()["run"]["run_id"]
    assert _send(api, "direct", "p.csv", plain("2026-02-01")).status_code == 201
    index = tmp_path / "landing" / "account_transactions" / "booked-rows.json"
    index.write_bytes(damaged.replace(b"RUN", json.dumps(run_id).encode()))
    assert_refused(api, lambda: _send(api, "direct", "q.csv", plain(same="Cafe Oy")))


def _upload(root: str, kind: str, start, results) -> None:
    from packages.pipelines import account_overlap

    original = account_overlap.booked_rows

    def slow(*args, **kwargs):
        rows = original(*args, **kwargs)
        time.sleep(0.3)  # Widen the gap between checking and recording.
        return rows

    account_overlap.booked_rows = slow
    service = AccountTransactionService(
        Path(root) / "landing", RunMetadataRepository(Path(root) / "runs.db")
    )
    start.wait()
    try:
        run = service.ingest_bytes(
            source_bytes=SOURCE if kind == "op" else plain(same="Cafe Oy"),
            file_name=f"{kind}.csv",
            account_id=ACCOUNT if kind == "op" else None,
        )
        results.put(run.passed)
    except ValueError:
        results.put(False)


def test_two_processes_cannot_both_book(tmp_path: Path) -> None:
    RunMetadataRepository(tmp_path / "runs.db")
    context = multiprocessing.get_context("spawn")
    start, results = context.Barrier(2), context.Queue()
    processes = [
        context.Process(target=_upload, args=(str(tmp_path), kind, start, results))
        for kind in ("op", "plain")
    ]
    for process in processes:
        process.start()
    for process in processes:
        process.join(60)
    assert sorted(results.get(timeout=5) for _ in processes) == [False, True]
