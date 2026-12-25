"""Answering, taking the answer back, and keeping the number out of sight.

All data here is synthetic.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

import duckdb
import pytest
from fastapi.testclient import TestClient

from apps.api.main import build_app
from packages.pipelines.transformation_service import TransformationService
from packages.platform.auth.contracts import UserRole
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import RunMetadataRepository
from tests.own_number_support import CARD, CURRENT, NORMAL, NUMBER, Cards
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
