"""Faults a review of taking files back found. All data is synthetic."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.pipelines.reporting_snapshots import SNAPSHOT_TABLE, PublicationSnapshotStore
from packages.pipelines.snapshot_history import SNAPSHOT_CAPTURE_TABLE
from tests.take_back_files_support import imported, source
from tests.take_back_support import Household, _rows, csv
from tests.test_attention_record_api import DuckPublicationStore

MART = "mart_household_overview"


@pytest.fixture
def home(tmp_path: Path) -> Household:
    return Household(tmp_path / "home")


_PUBLISHED_BY = {
    "account": "mart_monthly_cashflow",
    "subscriptions": "mart_subscription_summary",
    "contract_prices": "mart_contract_price_current",
    "budgets": "rpt_current_dim_budget",
    "loans": "mart_loan_overview",
}
_ACCOUNT = (
    csv(("2026-01-05", "Joint", "Grocer", "-40.00")),
    csv(("2026-01-06", "Joint", "Shop", "-7.00"), ("2026-02-06", "Joint", "Shop", "-8.00")),
)


@pytest.mark.parametrize("kind", _PUBLISHED_BY)
def test_an_import_finishing_while_another_publishes_is_published(
    home: Household, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    def load(household: Household, number: int) -> None:
        if kind == "account":
            household.imported(_ACCOUNT[number], f"{number}.csv")
        else:
            imported(household, kind, source(kind, 1 + 2 * number), f"{number}.csv")

    # Something published already, so that the tables exist.
    if kind == "account":
        home.imported(csv(("2026-01-01", "Joint", "Kiosk", "-1.00")))
    else:
        imported(home, kind, source(kind, 0))
    other = Household.__new__(Household)
    other.install, other.client = home.install, home.install.client()
    table = _PUBLISHED_BY[kind]
    original = DuckPublicationStore.replace_rows

    def while_writing(self, name, columns, rows):
        if name == table:
            monkeypatch.setattr(DuckPublicationStore, "replace_rows", original)
            load(other, 1)  # The rows here were read before this one.
        return original(self, name, columns, rows)

    monkeypatch.setattr(DuckPublicationStore, "replace_rows", while_writing)
    load(home, 0)

    query = f"SELECT * FROM {table}"
    assert _rows(home.install.published.store, query) == _rows(home.install.warehouse, query)


def _months(store) -> list[str]:
    return [
        month
        for (month,) in store.fetchall(
            f"SELECT DISTINCT reference_month FROM {SNAPSHOT_TABLE} ORDER BY 1"
        )
    ]


def _monthly(home: Household, month: int) -> str:
    return home.imported(
        csv((f"2026-{month:02d}-05", "Joint", "Shop", f"-{10 * month}.00")), f"{month}.csv"
    )


def _forget_past_months(home: Household, newest: str) -> None:
    """A warehouse restored from before the published copy's past months."""
    for table in (SNAPSHOT_TABLE, SNAPSHOT_CAPTURE_TABLE):
        home.install.warehouse.execute(
            f"DELETE FROM {table} WHERE reference_month < ?", [newest]
        )


@pytest.mark.parametrize("stopped", [False, True])
def test_months_only_the_published_copy_has_are_never_lost(
    home: Household, monkeypatch: pytest.MonkeyPatch, stopped: bool
) -> None:
    runs = [_monthly(home, month) for month in (1, 2, 3)]
    _forget_past_months(home, "2026-03")
    if stopped:  # After the warehouse, before the published copy.
        original = PublicationSnapshotStore.show

        def stop(self, *args, **kwargs):
            if self._p == "%s":
                monkeypatch.setattr(PublicationSnapshotStore, "show", original)
                raise RuntimeError("stopped")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(PublicationSnapshotStore, "show", stop)

    assert home.take_back(runs[2]).status_code == 200
    if stopped:
        home.restart()
    assert _months(home.install.published.store) == ["2026-01", "2026-02"]
    assert home.bring_back(runs[2]).status_code == 200
    assert _months(home.install.published.store) == ["2026-01", "2026-02", "2026-03"]


def test_a_capture_replaced_by_an_import_is_kept_first(home: Household) -> None:
    _monthly(home, 1)
    query = f"SELECT captured_at FROM {{}} WHERE publication_key = '{MART}'"
    [(before,)] = home.install.published.store.fetchall(query.format(SNAPSHOT_TABLE))
    _forget_past_months(home, "2026-02")

    home.imported(csv(("2026-01-09", "Joint", "Kiosk", "-2.00")), "more.csv")

    history = home.install.warehouse.fetchall(query.format(SNAPSHOT_CAPTURE_TABLE))
    assert (before,) in history
