"""Faults a review of taking files back found. All data is synthetic."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.take_back_files_support import imported, source
from tests.take_back_support import Household, _rows, csv
from tests.test_attention_record_api import DuckPublicationStore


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
