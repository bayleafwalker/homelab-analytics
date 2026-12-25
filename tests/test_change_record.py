"""Changes are only ever added, and the newest one of a target is its state."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from packages.pipelines.runs_in_force import (
    IMPORT,
    find_run_in_force,
    import_state,
    runs_in_force,
)
from packages.storage.change_record import ChangeConflict, ChangeRequest
from packages.storage.postgres_run_metadata import PostgresRunMetadataRepository
from packages.storage.run_metadata import (
    IngestionRunCreate,
    IngestionRunStatus,
    RunMetadataRepository,
)
from tests.postgres_test_support import running_postgres_container


@pytest.fixture(scope="module")
def postgres_dsn() -> Iterator[str]:
    with running_postgres_container() as dsn:
        yield dsn


@pytest.fixture(
    params=["sqlite", pytest.param("postgres", marks=[pytest.mark.slow, pytest.mark.integration])]
)
def store(request: pytest.FixtureRequest, tmp_path: Path) -> Any:
    if request.param == "sqlite":
        return RunMetadataRepository(tmp_path / "runs.db")
    dsn = request.getfixturevalue("postgres_dsn")
    return PostgresRunMetadataRepository(dsn, schema=f"c_{uuid.uuid4().hex[:8]}")


def land(store: Any, run_id: str, *, sha: str = "a", minute: int = 0, passed: bool = True) -> None:
    store.create_run(
        IngestionRunCreate(
            run_id=run_id,
            source_name="t",
            dataset_name="account_transactions",
            file_name="export.csv",
            raw_path="raw",
            manifest_path="manifest",
            sha256=sha,
            row_count=1,
            header=("booked_at",),
            status=IngestionRunStatus.LANDED if passed else IngestionRunStatus.REJECTED,
            passed=passed,
            created_at=datetime(2026, 12, 1, tzinfo=UTC) + timedelta(minutes=minute),
        )
    )


def change(run_id: str, in_force: bool, request_id: str, prior_seq: int = 0) -> ChangeRequest:
    return ChangeRequest(
        IMPORT, run_id, {"in_force": in_force}, "ada", request_id, prior_seq=prior_seq
    )


def in_force(store: Any) -> set[str]:
    return {run.run_id for run in runs_in_force(store)}


def test_taking_back_and_bringing_back_are_two_records(store: Any) -> None:
    land(store, "one")
    land(store, "two", sha="b", minute=1)
    land(store, "refused", sha="c", minute=2, passed=False)
    assert in_force(store) == {"one", "two"}

    out = store.record_change(change("one", False, "r1"))
    assert (out.actor, out.prior_seq, out.group_id) == ("ada", 0, "r1")
    assert out.recorded_at.tzinfo is not None
    assert in_force(store) == {"two"}

    back = store.record_change(change("one", True, "r2", out.seq))
    assert in_force(store) == {"one", "two"}
    assert store.list_changes(IMPORT, "one") == [out, back]
    assert store.list_changes(IMPORT, "two") == []


def test_a_repeated_request_is_stored_once(store: Any) -> None:
    out = store.record_change(change("one", False, "r1"))
    store.record_change(change("one", True, "r2", out.seq))

    assert store.record_change(change("one", False, "r1")) == out
    assert len(store.list_changes(IMPORT)) == 2
    with pytest.raises(ValueError):
        store.record_change(change("one", True, "r1"))


def test_the_second_of_two_changes_is_told(store: Any) -> None:
    out = store.record_change(change("one", False, "r1"))
    with pytest.raises(ChangeConflict, match="already changed") as conflict:
        store.record_change(change("one", False, "r2"))
    assert conflict.value.current == out


def test_two_changes_at_once_store_one(store: Any) -> None:
    def send(number: int) -> bool:
        try:
            store.record_change(change("one", False, f"r{number}"))
        except ChangeConflict:
            return False
        return True

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(send, range(8))) == 1
    assert len(store.list_changes(IMPORT)) == 1


def test_the_seq_moves_only_when_what_counts_changes(store: Any) -> None:
    landed = store.record_change(change("one", True, "landed"))
    assert import_state(store).seq == 0
    out = store.record_change(change("one", False, "r1", landed.seq))
    assert import_state(store).seq == out.seq
    store.record_change(change("two", True, "landed-two"))
    assert import_state(store).seq == out.seq
    assert import_state(store).taken_back == {"one"}


def test_other_targets_and_unknown_values_do_not_touch_imports(store: Any) -> None:
    land(store, "one")
    store.record_change(replace(change("one", False, "r1"), target_kind="balance"))
    # A later release may say more about an import, for example its account.
    store.record_change(replace(change("one", True, "r2"), value={"account": "Joint"}))
    assert in_force(store) == {"one"}


def test_a_file_is_found_among_the_imports_that_count(store: Any) -> None:
    land(store, "one")
    land(store, "two", minute=1)
    assert find_run_in_force(store, "a").run_id == "one"  # type: ignore[union-attr]
    store.record_change(change("one", False, "r1"))
    assert find_run_in_force(store, "a").run_id == "two"  # type: ignore[union-attr]
    store.record_change(change("two", False, "r2"))
    assert find_run_in_force(store, "a", "account_transactions") is None


def test_reopening_an_older_store_adds_the_table(tmp_path: Path) -> None:
    import sqlite3

    store = RunMetadataRepository(tmp_path / "runs.db")
    land(store, "one")
    with sqlite3.connect(tmp_path / "runs.db") as connection:
        connection.execute("DROP TABLE change_record")

    assert in_force(RunMetadataRepository(tmp_path / "runs.db")) == {"one"}
