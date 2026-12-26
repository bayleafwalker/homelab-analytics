"""The calendar's two published relations follow every change to the rows."""

from __future__ import annotations

import threading
import time
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from apps.api import import_changes
from packages.pipelines import almanac_reporting
from packages.storage.duckdb_store import WarehouseBusyError
from tests.own_number_support import CARD, CURRENT, Cards
from tests.take_back_support import Household, assert_same_figures, csv
from tests.test_warehouse_upgrade import FileInstall, _import, _old_warehouse, _upgrade

_FIRST = csv(
    ("2026-10-02", "Current", "Example Grocer", "-20.00"),
    ("2026-10-20", "Current", "Example Employer", "900.00"),
)
_SECOND = csv(("2026-11-05", "Joint", "Example Grocer", "-7.50"))


def _published(install: Household, relation: str, columns: str) -> list[tuple[Any, ...]]:
    published = install.install.published
    with published.lock:  # A check may be reading on its own thread.
        return sorted(published.store.fetchall(f"SELECT {columns} FROM {relation}"))


def _bookings(install: Household, columns: str = "booked_at, amount") -> list[tuple[Any, ...]]:
    return _published(install, "mart_almanac_transaction", columns)


_TABLES = (
    "mart_account_coverage",
    "mart_almanac_transaction",
    "almanac_published_stamp",
)


def _periods(install: Household) -> list[tuple[Any, ...]]:
    return _published(install, "mart_account_coverage", "account_key, first_row, last_row")


def test_imports_take_back_and_bring_back_publish_both(tmp_path: Path) -> None:
    home = Household(tmp_path / "a")
    home.imported(_FIRST)
    run_id = home.imported(_SECOND, "joint.csv")
    both = (_bookings(home), _periods(home))
    assert len(both[0]) == 3
    assert both[1] == [
        ("current", date(2026, 10, 2), date(2026, 10, 20)),
        ("joint", date(2026, 11, 5), date(2026, 11, 5)),
    ]

    assert home.take_back(run_id).status_code == 200
    never = Household(tmp_path / "b")
    never.imported(_FIRST)
    assert_same_figures(home, never)
    assert [p[0] for p in _periods(home)] == ["current"]

    assert home.bring_back(run_id).status_code == 200
    assert (_bookings(home), _periods(home)) == both


def test_a_category_change_reaches_the_rows(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.imported(_FIRST)
    response = home.client.put(
        "/categories/overrides/Example Grocer", params={"category": "groceries"}
    )
    assert response.status_code == 200, response.text
    assert ("Example Grocer", "groceries") in _bookings(home, "counterparty_name, category")


def test_an_answered_number_marks_own_moves(tmp_path: Path) -> None:
    home = Cards(tmp_path)
    home.imported(CURRENT, account="Current")
    home.imported(CARD, account="Card")
    assert not any(own for (own,) in _bookings(home, "own_move"))
    answer_id = home.answered()
    moved = [own for (own,) in _bookings(home, "own_move")]
    assert moved.count(True) == 6
    assert home.undo(answer_id).status_code == 200
    assert not any(own for (own,) in _bookings(home, "own_move"))


def test_an_upgraded_install_is_filled_when_the_app_starts(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.imported(_FIRST)
    expected = (_bookings(home), _periods(home))
    # As an earlier release left it: the rows, but neither relation.
    for table in _TABLES[:2]:
        home.install.warehouse.execute(f"DELETE FROM {table}")
    for table in _TABLES:
        home.install.published.store.execute(f"DROP TABLE {table}")
    home.restart()
    assert (_bookings(home), _periods(home)) == expected


def _calendar(home: Household, path: str = "month?month=2026-11") -> Any:
    return home.client.get(f"/reports/almanac/{path}")


def _publication_fails(home: Household, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise RuntimeError("published store is gone")

    monkeypatch.setattr(home.install.published, "replace_together", fail)


def test_a_failed_publication_answers_updating_until_it_has_succeeded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = Household(tmp_path)
    home.imported(_FIRST)
    before = (_bookings(home), _periods(home))
    _publication_fails(home, monkeypatch)
    home.upload(_SECOND, "joint.csv")
    # Neither relation moved without the other, and nothing old is answered.
    assert (_bookings(home), _periods(home)) == before
    for path in ("month?month=2026-11", "day?date=2026-11-05"):
        response = _calendar(home, path)
        assert response.status_code == 503, response.text
        assert response.json()["code"] == "calendar_updating"
    monkeypatch.undo()
    # The next start compares what is published, not how much of it.
    home.restart()
    assert _calendar(home).status_code == 200
    assert len(_bookings(home)) == 3


def test_a_publication_is_tried_again_without_anybody_asking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(import_changes, "_RETRY_SECONDS", (0.05,))
    home = Household(tmp_path)
    home.imported(_FIRST)
    # Only the outage ends: with the real delays back, an attempt that is just
    # failing would be followed by a wait longer than this test's.
    with monkeypatch.context() as outage:
        _publication_fails(home, outage)
        home.upload(_SECOND, "joint.csv")
    deadline = time.monotonic() + 20
    while len(_bookings(home)) != 3 and time.monotonic() < deadline:
        time.sleep(0.05)
    assert len(_bookings(home)) == 3


def test_a_busy_warehouse_at_start_is_tried_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = Household(tmp_path)
    home.imported(_FIRST)
    home.install.warehouse.execute("DELETE FROM mart_almanac_transaction")

    def busy(*args: object) -> None:
        raise WarehouseBusyError("held by another process")

    monkeypatch.setattr(almanac_reporting, "remember_files", busy)
    home.restart()
    assert _calendar(home).status_code == 503
    monkeypatch.undo()
    assert _calendar(home).status_code in (200, 503)
    home.restart()
    assert _calendar(home).status_code == 200


def test_what_an_older_release_changed_is_published_at_start(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.imported(_FIRST)
    home.imported(_SECOND, "joint.csv")
    # It changes the rows and knows nothing of these two relations: same counts.
    home.install.warehouse.execute(
        "UPDATE fact_transaction_current SET amount = -8.50 WHERE amount = -7.50"
    )
    home.restart()
    assert (date(2026, 11, 5), -8.5) in [
        (day, float(amount)) for day, amount in _bookings(home)
    ]


def test_an_empty_install_publishes_nothing_at_start(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.restart()
    assert not home.install.published.table_exists("mart_almanac_transaction")


def test_rows_of_an_earlier_release_show_after_the_upgrade(tmp_path: Path) -> None:
    path = _old_warehouse(tmp_path)
    old = FileInstall(tmp_path, path)
    _import(old.client())  # The old schema refuses the reports, the rows are loaded.
    old.warehouse.close()
    assert _upgrade(tmp_path)[0] == 0

    upgraded = FileInstall(tmp_path, path)
    upgraded.published = old.published
    with upgraded.client():
        pass
    store = upgraded.published.store
    assert store.fetchall("SELECT count(*) FROM mart_almanac_transaction") == [(5,)]
    assert store.fetchall("SELECT count(*) FROM mart_account_coverage") == [(1,)]


def _as_a_worker_left_it(home: Household) -> None:
    """The warehouse moved on, and publishing what it holds never happened."""
    store = home.install.published.store
    store.execute("DELETE FROM mart_almanac_transaction")
    store.execute("UPDATE almanac_published_stamp SET stamp = 'older'")


def _republished(home: Household) -> bool:
    deadline = time.monotonic() + 20
    while not _bookings(home) and time.monotonic() < deadline:
        time.sleep(0.05)
    return bool(_bookings(home))


def test_a_preview_does_not_wait_for_the_published_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = Household(tmp_path)
    run_id = home.imported(_FIRST)

    def unreachable(*args: object, **kwargs: object) -> None:
        raise OSError("not reachable")

    for read in ("table_exists", "fetchall_dicts"):
        monkeypatch.setattr(type(home.install.published), read, unreachable)
    assert home.client.get(f"/runs/{run_id}/take-back").status_code == 200


def _checked() -> None:
    for thread in threading.enumerate():
        if thread.name == "calendar-check":
            thread.join(20)


def test_being_asked_checks_now_and_then_without_holding_up_the_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(import_changes, "_RETRY_SECONDS", (0.05,))
    home = Household(tmp_path)
    home.imported(_FIRST)
    assert _calendar(home).status_code == 200  # Looks, and nothing differs.
    _checked()
    _as_a_worker_left_it(home)
    assert _calendar(home).status_code == 200
    _checked()
    assert not _bookings(home)  # Not again so soon.
    home.client = home.install.client()  # A process that has not looked yet.
    assert _calendar(home).status_code == 200  # The answer does not wait.
    _checked()
    assert _republished(home)
