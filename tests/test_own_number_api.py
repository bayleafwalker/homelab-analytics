"""Answering, taking the answer back, and keeping the number out of sight.

All data here is synthetic.
"""

from __future__ import annotations

import logging
import shutil
import threading
import time
from pathlib import Path
from typing import Any

import duckdb
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import apps.api.app as api_app
from apps.api.main import build_app
from packages.pipelines.runs_in_force import OWN_ACCOUNT
from packages.pipelines.transformation_service import TransformationService
from packages.platform.auth.contracts import UserRole
from packages.storage.change_record import ChangeRequest
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import RunMetadataRepository
from tests.own_number_support import (
    CARD,
    CARD_COMPANY,
    CURRENT,
    NORMAL,
    NUMBER,
    Cards,
    account_export,
)
from tests.test_api_auth import _build_client, _csrf_headers
from tests.test_api_warehouse_sessions import _manager, _settings


@pytest.fixture
def home(tmp_path: Path) -> Cards:
    household = Cards(tmp_path / "home")
    household.imported(CURRENT, "current.csv", "Current")
    household.imported(CARD, "card.csv", "Card")
    return household


#: As the bank prints it, without spaces, and in the file's other spelling.
_SPELLINGS = (NUMBER, NORMAL, NORMAL.lower(), NUMBER[5:], NORMAL[4:])


def _no_number(text: str, where: str) -> None:
    for spelling in _SPELLINGS:
        assert spelling not in text, where


def test_the_number_is_in_no_answer_url_log_warehouse_or_published_table(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    settings = _settings(tmp_path)
    seen: list[str] = []
    with TestClient(build_app(settings)) as client:

        def call(method: str, url: str, **kwargs: Any) -> Any:
            response = client.request(method, url, **kwargs)
            seen.extend((str(response.url), response.text))
            return response

        for name, content, account in (("a.csv", CURRENT, "Current"), ("b.csv", CARD, "Card")):
            uploaded = call(
                "POST",
                "/ingest/account-transactions",
                data={"account_id": account},
                files={"file": (name, content, "text/csv")},
            )
            assert uploaded.status_code == 201, uploaded.text
        [question] = call("GET", "/own-accounts").json()["questions"]
        address = f"/own-accounts/questions/{question['run_id']}/{question['row_number']}"
        assert call("GET", address + "/preview", params={"account_id": "Card"}).status_code == 200
        body = {"own": True, "account_id": "Card"}
        answer = call("POST", address, json=body).json()["answer_id"]
        call("POST", address, json=body)  # Refused.
        call("POST", address, json={"own": True, "account_id": "Nowhere"})
        call("POST", f"/own-accounts/{answer}/take-back", json={})
        call("POST", f"/own-accounts/{answer}/bring-back", json={})
        for url in (
            "/own-accounts",
            "/runs",
            "/runs/changes",
            f"/runs/{question['run_id']}",
            "/reports/monthly-cashflow",
            "/reports/household-overview",
            "/reports/cashflow-map?include_transfers=true",
        ):
            call("GET", url)
        warehouse = _manager(client)
    warehouse.stop()

    _no_number("\n".join(seen), "an answer or URL")
    _no_number(caplog.text, "the log")
    _no_number("\n".join(repr(record.__dict__) for record in caplog.records), "a log field")
    with duckdb.connect(str(settings.resolved_analytics_database_path), read_only=True) as connection:
        for (table,) in connection.execute("SHOW TABLES").fetchall():
            rows = connection.execute(f'SELECT * FROM "{table}"').fetchall()
            _no_number(repr(rows), table)
        assert connection.execute("SELECT count(*) FROM own_number_payment").fetchone()[0] == 3
    for path in settings.resolved_analytics_database_path.parent.glob("*.duckdb*"):
        for spelling in _SPELLINGS:
            assert spelling.encode() not in path.read_bytes(), path.name


def test_one_answer_per_number_and_a_repeated_click_is_one_change(home: Cards) -> None:
    question = home.question()
    first = home.answer_question(question, request_id="click")
    again = home.answer_question(question, request_id="click")
    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json() == again.json()
    for late in (
        home.answer_question(question),
        home.answer_question(question, own=False, request_id="click"),
    ):
        assert (late.status_code, late.json()["detail"]) == (409, "This was already answered.")
    answer = first.json()["answer_id"]
    assert home.undo(answer, request_id="undo").status_code == 200
    assert home.undo(answer, request_id="undo").status_code == 200
    assert home.undo(answer).status_code == 409
    assert home.redo(answer).status_code == 200
    assert home.redo(answer).status_code == 409
    assert home.undo(answer, request_id="undo").status_code == 409  # Too old by now.
    assert home.redo("nothing").status_code == 404
    [said] = home.overview()["answers"]
    assert [change["action"] for change in said["changes"]] == [
        "answered",
        "taken_back",
        "brought_back",
    ]
    assert said["changes"][0]["actor"]


def test_only_what_the_question_offers_can_be_answered(home: Cards) -> None:
    question = home.question()
    assert home.answer_question(question, account="Current").status_code == 409
    assert home.answer_question(question, account=None).status_code == 400
    wrong = {**question, "row_number": question["row_number"] + 99}
    assert home.answer_question(wrong).status_code == 409
    assert home.overview()["answers"] == []


@pytest.mark.parametrize("second_own", [True, False], ids=["yes and yes", "yes and no"])
def test_of_two_answers_at_once_one_wins(tmp_path: Path, second_own: bool) -> None:
    settings = _settings(tmp_path)
    with TestClient(build_app(settings)) as client:
        for name, content, account in (("a.csv", CURRENT, "Current"), ("b.csv", CARD, "Card")):
            client.post(
                "/ingest/account-transactions",
                data={"account_id": account},
                files={"file": (name, content, "text/csv")},
            )
        [question] = client.get("/own-accounts").json()["questions"]
        address = f"/own-accounts/questions/{question['run_id']}/{question['row_number']}"
        together = threading.Barrier(2)
        responses: list[Any] = []

        def answer(own: bool) -> None:
            together.wait(10)
            responses.append(
                client.post(address, json={"own": own, "account_id": "Card" if own else None})
            )

        threads = [threading.Thread(target=answer, args=(own,)) for own in (True, second_own)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        assert sorted(response.status_code for response in responses) == [200, 409]
        [lost] = [response for response in responses if response.status_code == 409]
        assert lost.json()["detail"] == "This was already answered."
        assert len(client.get("/own-accounts").json()["answers"]) == 1
        warehouse = _manager(client)
    warehouse.stop()


def _signed_in(client: TestClient, name: str) -> dict[str, str]:
    client.cookies.clear()
    login = client.post("/auth/login", json={"username": name, "password": f"{name}-password"})
    assert login.status_code == 200, login.text
    return _csrf_headers(client)


def test_a_reader_may_look_and_only_an_operator_may_answer(tmp_path: Path) -> None:
    client = _build_client(
        str(tmp_path),
        transformation_service=TransformationService(
            DuckDBStore.memory(), run_metadata_store=RunMetadataRepository(tmp_path / "runs.db")
        ),
        users=(("ada", "ada-password", UserRole.ADMIN), ("rea", "rea-password", UserRole.READER)),
    )
    assert client.get("/own-accounts").status_code == 401
    headers = _signed_in(client, "ada")
    for name, content, account in (("a.csv", CURRENT, "Current"), ("b.csv", CARD, "Card")):
        client.post(
            "/ingest/account-transactions",
            headers=headers,
            data={"account_id": account},
            files={"file": (name, content, "text/csv")},
        )
    [question] = client.get("/own-accounts").json()["questions"]
    address = f"/own-accounts/questions/{question['run_id']}/{question['row_number']}"
    body = {"own": True, "account_id": "Card"}
    assert client.post(address, json=body).status_code == 403  # No CSRF token.
    reader = _signed_in(client, "rea")
    assert client.get("/own-accounts").status_code == 200
    assert client.post(address, json=body, headers=reader).status_code == 403
    assert (
        client.get(address + "/preview", params={"account_id": "Card"}).status_code == 403
    )
    answer = client.post(address, json=body, headers=_signed_in(client, "ada")).json()["answer_id"]
    [said] = client.get("/own-accounts").json()["answers"]
    assert [change["actor"] for change in said["changes"]] == ["ada"]
    reader = _signed_in(client, "rea")
    for action in ("take-back", "bring-back"):
        response = client.post(f"/own-accounts/{answer}/{action}", json={}, headers=reader)
        assert response.status_code == 403


def _upload(client: TestClient, name: str, content: bytes, account: str) -> None:
    response = client.post(
        "/ingest/account-transactions",
        data={"account_id": account},
        files={"file": (name, content, "text/csv")},
    )
    assert response.status_code == 201, response.text


def _expenses(client: TestClient) -> dict[str, float]:
    rows = client.get("/reports/monthly-cashflow").json()["rows"]
    return {row["booking_month"]: float(row["expense"]) for row in rows}


def test_two_threads_answering_one_question_record_one_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made: list[Any] = []

    class Captured(api_app.OwnAccounts):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            made.append(self)

        def _offered(self, number: str, account_id: str | None) -> str | None:
            offered = super()._offered(number, account_id)
            time.sleep(0.3)  # Whoever is not held off gets in between.
            return offered

    monkeypatch.setattr(api_app, "OwnAccounts", Captured)
    with TestClient(build_app(_settings(tmp_path))) as client:
        _upload(client, "a.csv", CURRENT, "Current")
        _upload(client, "b.csv", CARD, "Card")
        [question] = client.get("/own-accounts").json()["questions"]
        start = threading.Barrier(2)
        outcomes: list[Any] = []

        def answer(request_id: str) -> None:
            start.wait(timeout=10)
            try:
                made[-1].answer(
                    question["run_id"],
                    question["row_number"],
                    own=True,
                    account_id="Card",
                    actor="test",
                    request_id=request_id,
                )
                outcomes.append(200)
            except HTTPException as exc:
                outcomes.append(exc.status_code)

        threads = [threading.Thread(target=answer, args=(name,)) for name in ("a", "b")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        answers = client.get("/own-accounts").json()["answers"]
        warehouse = _manager(client)
    warehouse.stop()

    assert sorted(outcomes) == [200, 409]
    assert len(answers) == 1


def test_an_older_warehouse_copy_is_brought_up_to_the_answer(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    database = settings.resolved_analytics_database_path
    older = tmp_path / "older"
    older.mkdir()

    def stop(client: TestClient) -> None:
        _manager(client).stop()

    with TestClient(build_app(settings)) as client:
        _upload(client, "a.csv", CURRENT, "Current")
        _upload(client, "b.csv", CARD, "Card")
        stop(client)
    for path in database.parent.glob(database.name + "*"):
        shutil.copy(path, older / path.name)
    with TestClient(build_app(settings)) as client:
        before = _expenses(client)
        [question] = client.get("/own-accounts").json()["questions"]
        address = f"/own-accounts/questions/{question['run_id']}/{question['row_number']}"
        assert client.post(address, json={"own": True, "account_id": "Card"}).status_code == 200
        answered = _expenses(client)
        stop(client)
    for path in database.parent.glob(database.name + "*"):
        path.unlink()
    for path in older.iterdir():
        shutil.copy(path, database.parent / path.name)
    with TestClient(build_app(settings)) as client:
        restored = _expenses(client)
        stop(client)

    assert answered != before
    assert restored == answered


def test_a_number_answered_as_the_paying_account_leaves_nothing_out(tmp_path: Path) -> None:
    household = Cards(tmp_path)
    RunMetadataRepository(tmp_path / "runs.db").record_change(
        ChangeRequest(
            target_kind=OWN_ACCOUNT,
            target_id="said",
            value={"number": NORMAL, "account_id": "Current", "own": True},
            actor="test",
            request_id="said",
        )
    )
    household.imported(
        account_export(
            ("2026-10-01", "150,00", "Example Holder", "S1"),
            ("2026-10-02", "-150,00", CARD_COMPANY, "S2", NUMBER),
        ),
        "current.csv",
        "Current",
    )

    assert household.months() == {"2026-10": (150.0, 150.0)}
    [answer] = household.overview()["answers"]
    assert (answer["left_out_count"], answer["no_file"]) == (0, False)


def test_an_account_no_file_counts_for_is_said_at_the_answer(home: Cards) -> None:
    home.answered()
    assert home.overview()["answers"][0]["no_file"] is False
    [card] = [
        run["run_id"]
        for run in home.client.get("/runs").json()["runs"]
        if run["file_name"] == "card.csv"
    ]
    assert home.take_back(card).status_code == 200
    home.imported(CARD, "card.csv", "Visa Gold")

    [answer] = home.overview()["answers"]

    assert (answer["no_file"], answer["account_id"]) == (True, "Card")
    assert home.undo(answer["answer_id"]).status_code == 200
    assert "Visa Gold" in {a["account_id"] for a in home.question()["accounts"]}
