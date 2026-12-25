"""The calendar's two published relations follow every change to the rows."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from tests.own_number_support import CARD, CURRENT, Cards
from tests.take_back_support import Household, assert_same_figures, csv
from tests.test_warehouse_upgrade import FileInstall, _import, _old_warehouse, _upgrade

_FIRST = csv(
    ("2026-10-02", "Current", "Example Grocer", "-20.00"),
    ("2026-10-20", "Current", "Example Employer", "900.00"),
)
_SECOND = csv(("2026-11-05", "Joint", "Example Grocer", "-7.50"))


def _published(install: Household, relation: str, columns: str) -> list[tuple[Any, ...]]:
    store = install.install.published.store
    return sorted(store.fetchall(f"SELECT {columns} FROM {relation}"))


def _bookings(install: Household, columns: str = "booked_at, amount") -> list[tuple[Any, ...]]:
    return _published(install, "mart_almanac_transaction", columns)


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
    for table in ("mart_account_coverage", "mart_almanac_transaction"):
        home.install.warehouse.execute(f"DELETE FROM {table}")
        home.install.published.store.execute(f"DROP TABLE {table}")
    home.restart()
    assert (_bookings(home), _periods(home)) == expected


def test_a_stop_between_refresh_and_publication_is_finished(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.imported(_FIRST)
    expected = _bookings(home)
    home.install.published.store.execute("DELETE FROM mart_almanac_transaction")
    home.restart()
    assert _bookings(home) == expected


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
