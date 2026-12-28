"""One thread at a time per warehouse handle: DuckDB connections are not thread-safe."""

from __future__ import annotations

import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

import apps.api.import_changes as api_changes
import packages.pipelines.import_changes as settling
import packages.pipelines.reporting_service as api_reporting
from apps.api.main import build_app
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.warehouse_session import (
    WarehouseSessionManager,
    WarehouseSessionTransformationService,
    build_read_only_aware_service_factory,
)
from packages.storage.duckdb_store import DuckDBStore, WarehouseBusyError, WarehouseInUseError
from tests.test_api_warehouse_sessions import _manager, _settings
from tests.test_saved_uploads import _fail_once


@pytest.fixture()
def manager(tmp_path: Path):
    manager = WarehouseSessionManager(
        tmp_path / "warehouse.duckdb", build_read_only_aware_service_factory()
    )
    with manager.lease(write=True) as service:
        service.store.execute("CREATE TABLE t (writer INTEGER, turn INTEGER)")
    yield manager
    manager.stop()


@pytest.mark.parametrize("first", [False, True], ids=["read", "write"])
@pytest.mark.parametrize("second", [False, True], ids=["read", "write"])
def test_a_second_thread_waits_for_the_handle(
    manager: WarehouseSessionManager, first: bool, second: bool
) -> None:
    waiting, entered = threading.Event(), threading.Event()

    def other() -> None:
        waiting.set()
        with manager.lease(write=second):
            entered.set()

    thread = threading.Thread(target=other)
    with manager.lease(write=first):
        thread.start()
        assert waiting.wait(10)
        assert not entered.wait(0.3)
    assert entered.wait(10)
    thread.join(10)


def test_a_failed_write_neither_undoes_nor_commits_another_threads_write(
    manager: WarehouseSessionManager,
) -> None:
    started, errors = threading.Event(), []

    def succeeds() -> None:
        assert started.wait(10)
        try:
            # Outside a transaction of its own, so it would join an open one.
            with manager.lease(write=True) as service:
                service.store.execute("INSERT INTO t VALUES (2, 0)")
        except Exception as exc:
            errors.append(repr(exc))

    other = threading.Thread(target=succeeds)
    other.start()
    with pytest.raises(RuntimeError, match="stopped"):
        with manager.lease(write=True) as service, service.store.atomic():
            service.store.execute("INSERT INTO t VALUES (1, 0)")
            started.set()
            other.join(0.5)
            raise RuntimeError("stopped")
    other.join(10)
    assert errors == []
    with manager.lease(write=False) as service:
        assert service.store.fetchall("SELECT writer FROM t") == [(2,)]


def test_one_thread_may_nest_its_leases(manager: WarehouseSessionManager) -> None:
    with manager.lease(write=True), manager.lease(write=True), manager.lease(write=False):
        pass
    manager.close()  # An idle read-write handle would serve the reads below.
    with manager.lease(write=False), manager.lease(write=False):
        with pytest.raises(RuntimeError, match="Nested warehouse write"):
            with manager.lease(write=True):
                pass
    with manager.lease(write=True):  # Nothing is left held after the refusal.
        pass


@pytest.mark.parametrize("write", [False, True], ids=["read", "write"])
def test_waiting_ends_with_a_clear_error(
    manager: WarehouseSessionManager, monkeypatch: pytest.MonkeyPatch, write: bool
) -> None:
    monkeypatch.setattr(manager, "wait_timeout_seconds", 0.2, raising=False)

    def attempt() -> float:
        started = time.monotonic()
        with pytest.raises(WarehouseBusyError, match="still in use"):
            with manager.lease(write=write):
                pass
        return time.monotonic() - started

    with ThreadPoolExecutor(1) as pool, manager.lease(write=True):
        assert pool.submit(attempt).result(10) < 5
    with manager.lease(write=write):
        pass


@pytest.mark.parametrize(("readers", "writers"), [(4, 0), (3, 1), (0, 3)])
def test_many_threads_leave_exactly_the_successful_writes(
    manager: WarehouseSessionManager, readers: int, writers: int
) -> None:
    errors: list[str] = []
    kept: list[tuple[int, int]] = []

    def read(_: int) -> None:
        for _turn in range(60):
            with manager.lease(write=False) as service:
                rows = service.store.fetchall("SELECT writer, turn FROM t")
            if any(count != 3 for count in Counter(rows).values()):
                errors.append("half a write was visible")

    def write(writer: int) -> None:
        for turn in range(40):
            try:
                with manager.lease(write=True) as service, service.store.atomic():
                    for _ in range(3):
                        service.store.execute("INSERT INTO t VALUES (?, ?)", [writer, turn])
                    if turn % 4 == 0:
                        raise LookupError("on purpose")
                kept.append((writer, turn))
            except LookupError:
                pass

    def guarded(work, number: int) -> None:
        try:
            work(number)
        except Exception as exc:
            errors.append(repr(exc))

    threads = [
        threading.Thread(target=guarded, args=(work, number))
        for work, count in ((read, readers), (write, writers))
        for number in range(count)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    assert errors == []
    assert len(kept) == 30 * writers
    with manager.lease(write=False) as service:
        rows = service.store.fetchall("SELECT writer, turn FROM t")
    assert Counter(rows) == Counter({key: 3 for key in kept})


# -- through the API ----------------------------------------------------------


@pytest.fixture()
def client(tmp_path: Path):
    with TestClient(build_app(_settings(tmp_path))) as client:
        yield client
    _manager(client).stop()


def _upload(client: TestClient, name: str, *amounts: str):
    rows = "".join(f"2026-01-0{n},{name},Shop {name},{a},EUR,x\n" for n, a in enumerate(amounts, 1))
    source = "booked_at,account_id,counterparty_name,amount,currency,description\n" + rows
    return client.post(
        "/ingest/account-transactions",
        files={"file": (f"{name}.csv", source.encode(), "text/csv")},
    )


def _uploaded(client: TestClient, name: str, *amounts: str) -> str:
    response = _upload(client, name, *amounts)
    assert response.status_code == 201, response.text
    return response.json()["run"]["run_id"]


def _loaded(client: TestClient) -> list[tuple[str, str]]:
    with _manager(client).lease(write=False) as service:
        return service.store.fetchall(
            "SELECT account_id, CAST(amount AS VARCHAR) FROM fact_transaction_current ORDER BY ALL"
        )


def _expected(**accounts: tuple[str, ...]) -> list[tuple[str, str]]:
    return sorted((name, f"{a}.0000") for name, amounts in accounts.items() for a in amounts)


def test_uploads_and_a_take_back_sent_at_once(client: TestClient) -> None:
    wrong = _uploaded(client, "wrong", "-1", "-2")
    with ThreadPoolExecutor(3) as pool:
        uploads = [pool.submit(_upload, client, name, "-3", "-4") for name in ("one", "two")]
        back = pool.submit(client.post, f"/runs/{wrong}/take-back", json={})
        assert [upload.result(60).status_code for upload in uploads] == [201, 201]
        assert back.result(60).status_code == 200
    assert _loaded(client) == _expected(one=("-3", "-4"), two=("-3", "-4"))


@pytest.mark.parametrize("retry_fails", [False, True])
def test_an_upload_while_the_background_retry_is_in_its_transaction(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, retry_fails: bool
) -> None:
    wrong = _uploaded(client, "wrong", "-1", "-2")
    monkeypatch.setattr(api_changes, "_RETRY_SECONDS", (0.01,))
    inside, go_on = threading.Event(), threading.Event()
    original = settling.write_import_mark

    def pause_once(*args, **kwargs):
        if threading.current_thread().name == "import-changes" and not inside.is_set():
            inside.set()
            go_on.wait(1)
            if retry_fails:
                raise RuntimeError("stopped again")
        return original(*args, **kwargs)

    monkeypatch.setattr(settling, "write_import_mark", pause_once)
    _fail_once(monkeypatch, settling, "apply_import_changes", RuntimeError("stopped"))
    response = client.post(f"/runs/{wrong}/take-back", json={})
    assert response.json()["figures_updated"] is False
    assert inside.wait(10)

    _uploaded(client, "right", "-3", "-4")
    go_on.set()
    deadline = time.monotonic() + 20
    while _loaded(client) != _expected(right=("-3", "-4")) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _loaded(client) == _expected(right=("-3", "-4"))


def _budgets(client: TestClient, name: str, *amounts: int):
    header = "budget_name,category,period_type,target_amount,currency,effective_from,effective_to"
    rows = [f"{name} {a},c{a},monthly,{a},EUR,2026-01," for a in amounts]
    return client.post(
        "/ingest/configured-csv",
        data={"upload_path": "/upload/budgets", "source_name": "browser-upload"},
        files={"file": (f"{name}.csv", "\n".join([header, *rows, ""]).encode(), "text/csv")},
    )


@pytest.mark.parametrize("reading_again", [False, True], ids=["upload", "file of an old release"])
def test_no_other_thread_gets_the_handle_while_a_file_is_loaded(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, reading_again: bool
) -> None:
    """Closing the handle halfway undoes the kept rows, and the figures with the next file."""
    if reading_again:
        assert _budgets(client, "first", 1, 2).status_code == 201
        with _manager(client).lease(write=True) as service:  # As an earlier release left it.
            service.store.execute("DELETE FROM imported_file_run")
            service.store.execute("DELETE FROM imported_file_row")
    halfway, done = threading.Event(), threading.Event()
    original = DuckDBStore.insert_rows_or_ignore

    def pause_once(self: DuckDBStore, table: str, rows):
        result = original(self, table, rows)
        if table == "imported_file_row" and not halfway.is_set():
            halfway.set()
            done.wait(1)
        return result

    monkeypatch.setattr(DuckDBStore, "insert_rows_or_ignore", pause_once)
    # The upload of another file of this kind first reads those not read yet.
    with ThreadPoolExecutor(1) as pool:
        upload = pool.submit(_budgets, client, "second", 3, 4)
        assert halfway.wait(20)
        _manager(client).close()  # What the end of another request does.
        done.set()
        assert upload.result().status_code == 201
    with _manager(client).lease(write=False) as service:
        targets = service.store.fetchall("SELECT target_amount FROM fact_budget_target")
        kept = service.store.fetchall("SELECT count(*) FROM imported_file_row")
    expected = [1, 2, 3, 4] if reading_again else [3, 4]
    assert sorted(int(amount) for (amount,) in targets) == expected
    assert kept == [(len(expected),)]


def test_a_transaction_over_single_calls_is_refused(manager: WarehouseSessionManager) -> None:
    with pytest.raises(RuntimeError, match="one lease"):
        WarehouseSessionTransformationService(manager).store.atomic()


def test_snapshots_stop_waiting_after_the_first_that_waited_in_vain(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    waited: list[str] = []

    def in_use(self: ReportingService, name: str) -> str:
        waited.append(name)
        raise WarehouseInUseError(15)

    monkeypatch.setattr(ReportingService, "_get_publication_relation", in_use)
    monkeypatch.setattr(ReportingService, "_warehouse_reference_month", lambda self: "2026-01")
    service = ReportingService(client.app.state.warehouse_transformation_service)  # type: ignore[attr-defined]
    names = sorted(api_reporting.SNAPSHOT_PUBLICATIONS)
    assert len(names) > 1
    assert service.capture_publication_snapshots(names) == []
    assert waited == names[:1]


# -- the retry in the background ----------------------------------------------


class _Retry(api_changes.ImportChanges):
    """Counts settles; each runs what the test planned for it."""

    def __init__(self, plan: list) -> None:
        super().__init__(
            service=SimpleNamespace(metadata_repository=None),  # type: ignore[arg-type]
            transformation_service=None,
            reporting_service=None,
            unfinished_imports=None,  # type: ignore[arg-type]
            household_timezone=ZoneInfo("UTC"),
        )
        self.plan, self.settled, self.at_once, self.most = plan, 0, 0, 0

    def settle(self) -> bool:
        self.at_once += 1
        self.most = max(self.most, self.at_once)
        try:
            number, self.settled = self.settled, self.settled + 1
            if number < len(self.plan):
                self.plan[number]()
            return True
        finally:
            self.at_once -= 1

    def _finish_answered(self) -> None:
        """There are no files here."""

    def finished(self) -> bool:
        deadline = time.monotonic() + 10
        while self._thread is not None and time.monotonic() < deadline:
            time.sleep(0.005)
        return self._thread is None


def _fail() -> None:
    raise RuntimeError("stopped")


@pytest.fixture()
def _fast_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api_changes, "_RETRY_SECONDS", (0.01,))


@pytest.mark.usefixtures("_fast_retry")
def test_a_change_during_a_retry_is_settled_by_the_same_thread() -> None:
    inside, go_on = threading.Event(), threading.Event()

    def pause() -> None:
        inside.set()
        assert go_on.wait(10)

    changes = _Retry([pause])
    changes._continue_later()
    assert inside.wait(10)
    changes._continue_later()  # A second change whose own update failed.
    time.sleep(0.1)
    go_on.set()
    assert changes.finished()
    assert (changes.settled, changes.most) == (2, 1)


@pytest.mark.usefixtures("_fast_retry")
def test_the_retry_repeats_until_it_succeeds_and_can_start_again() -> None:
    changes = _Retry([_fail, _fail])
    changes._continue_later()
    assert changes.finished()
    assert changes.settled == 3
    changes._continue_later()
    assert changes.finished()
    assert changes.settled == 4


def test_a_retry_that_cannot_start_does_not_prevent_the_next(
    monkeypatch: pytest.MonkeyPatch, _fast_retry: None
) -> None:
    changes = _Retry([])
    with monkeypatch.context() as broken:
        broken.setattr(threading.Thread, "start", lambda self: _fail())
        with pytest.raises(RuntimeError):
            changes._continue_later()
    changes._continue_later()
    assert changes.finished()
    assert changes.settled == 1


def test_stopping_the_app_ends_the_retry() -> None:
    changes = _Retry([])
    changes._continue_later()  # Waits two seconds before its first attempt.
    changes.stop()
    assert changes.finished()
    assert changes.settled == 0


def test_waiting_for_another_update_ends_with_a_clear_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert api_changes._WAIT_SECONDS <= 15
    assert _manager(client).wait_timeout_seconds <= 15
    monkeypatch.setattr(api_changes, "_WAIT_SECONDS", 0.1)
    changes = _Retry([])
    changes._transformation = object()
    with changes._lock, pytest.raises(WarehouseBusyError, match="still in use"):
        api_changes.ImportChanges.settle(changes)
