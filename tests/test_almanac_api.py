"""The calendar's endpoints, on invented households."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from apps.api.routes import almanac_routes
from packages.pipelines.reporting_service import ReportingService
from packages.pipelines.transformation_service import TransformationService
from packages.shared.public_holidays import holiday_country, public_holidays
from packages.storage.auth_store import UserRole
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.run_metadata import RunMetadataRepository
from tests.own_number_support import CARD, CURRENT, Cards
from tests.take_back_support import Household, csv
from tests.test_api_auth import _build_client

_CURRENT = csv(
    ("2026-11-03", "Current", "Example Grocer", "-40.00"),
    ("2026-11-28", "Current", "Example Employer", "2000.00"),
    ("2026-12-02", "Current", "Example Grocer", "-25.50"),
    ("2026-12-09", "Current", "Example Landlord", "-700.00"),
)
_JOINT = csv(
    ("2026-11-04", "Joint", "Example Grocer", "-10.00"),
    ("2026-11-30", "Joint", "Example Grocer", "-5.00"),
)


@pytest.fixture(autouse=True)
def _today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        almanac_routes, "_now", lambda: datetime(2026, 12, 26, 12, tzinfo=UTC)
    )


def _month(home: Household, month: str | None = None) -> dict[str, Any]:
    response = home.client.get(
        "/reports/almanac/month", params={"month": month} if month else {}
    )
    assert response.status_code == 200, response.text
    return response.json()


def _day(home: Household, day: str) -> dict[str, Any]:
    response = home.client.get("/reports/almanac/day", params={"date": day})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def home(tmp_path: Path) -> Household:
    household = Household(tmp_path)
    household.imported(_CURRENT, "current20261101-20261218.csv")
    household.imported(_JOINT, "joint.csv")
    return household


def test_the_month_view(home: Household) -> None:
    view = _month(home)
    assert (view["month"], view["today"], view["currencies"]) == ("2026-12", "2026-12-26", ["EUR"])
    assert view["accounts"] == [
        {"name": "Current", "periods": [
            {"from": "2026-11-01", "to": "2026-12-18", "basis": "stated"}]},
        {"name": "Joint", "periods": [
            {"from": "2026-11-04", "to": "2026-11-30", "basis": "rows"}]},
    ]
    days = view["days"]
    assert [d["state"] for d in days] == ["some"] * 18 + ["none"] * 8 + ["later"] * 5
    assert days[8]["figures"]["EUR"]["out"] == "700.0000"
    assert days[8]["missing"] == [
        {"account": "Joint", "known_to": "2026-11-30", "known_to_basis": "rows",
         "known_from": None}
    ]
    assert days[5]["holiday"] == {"fi": "Itsenäisyyspäivä", "en": "Independence Day"}
    totals = view["totals"]["EUR"]
    assert (totals["out"], totals["net"], totals["complete"], totals["accounts_total"]) == (
        "725.5000", "-725.5000", False, 2,
    )
    november = view["months"]["EUR"][-2]
    assert (november["month"], november["accounts_whole"], november["accounts_partly"]) == (
        "2026-11", 1, 1,
    )
    assert view["months"]["EUR"][0]["in"] is None
    assert view["comparison"] == {
        "EUR": {
            "accounts": ["Current"], "all_accounts": False, "to": "2026-12-18",
            "previous_to": "2026-11-18", "out": "725.5000", "previous_out": "40.0000",
        }
    }


def test_the_rows_of_a_day(home: Household) -> None:
    view = _day(home, "2026-12-09")
    assert (view["state"], view["count"]) == ("some", 1)
    assert view["rows"] == [
        {"payee": "Example Landlord", "account": "Current", "amount": "-700.0000",
         "currency": "EUR", "category": None, "own_move": False}
    ]


def test_months_equal_the_monthly_cashflow(tmp_path: Path) -> None:
    home = Cards(tmp_path)
    home.imported(CURRENT, account="Current")
    home.imported(CARD, account="Card")
    home.answered()
    cashflow = home.client.get("/reports/monthly-cashflow").json()["rows"]
    assert len(cashflow) == 4
    for row in cashflow:
        view = _month(home, row["booking_month"])
        totals = view["totals"][row["currency"]]
        assert (Decimal(totals["in"]), Decimal(totals["out"]), Decimal(totals["net"])) == (
            Decimal(row["income"]), Decimal(row["expense"]), Decimal(row["net"]),
        ), row["booking_month"]
        days = [d["figures"].get(row["currency"]) for d in view["days"]]
        assert sum(Decimal(d["out"]) for d in days if d) == Decimal(row["expense"])


def test_an_empty_install_knows_nothing(tmp_path: Path) -> None:
    home = Household(tmp_path)
    view = _month(home)
    assert (view["accounts"], view["currencies"], view["totals"]) == ([], [], {})
    assert {d["state"] for d in view["days"]} == {"none", "later"}
    assert _day(home, "2026-12-01")["rows"] == []


def test_a_refused_upload_changes_nothing(home: Household) -> None:
    before = _month(home)
    again = home.upload(_CURRENT, "current20261101-20261223.csv")
    assert again.json()["run"]["passed"] is False
    assert _month(home) == before


def test_no_run_record_is_read_to_answer(
    home: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a run was read")

    for name in ("list_runs", "get_run"):
        monkeypatch.setattr(RunMetadataRepository, name, refuse)
    assert _month(home)["accounts"][0]["periods"][0]["basis"] == "stated"
    assert _day(home, "2026-12-09")["count"] == 1


def test_a_taken_back_file_states_nothing(home: Household) -> None:
    run_id = home.imported(
        csv(("2026-12-20", "Joint", "Example Grocer", "-1.00")),
        "joint20261201-20261220.csv",
    )
    assert _day(home, "2026-12-05")["state"] == "known"
    assert home.take_back(run_id).status_code == 200
    assert _day(home, "2026-12-05")["state"] == "some"
    assert home.bring_back(run_id).status_code == 200
    assert _day(home, "2026-12-05")["state"] == "known"


def test_a_wrong_month_or_date_is_a_clean_error(home: Household) -> None:
    for query in (
        "month?month=2026-13", "month?month=202612", "month?month=0000-01",
        "month?month=9999-12", "day?date=2026-02-30", "day?date=x", "day?date=0001-01-01",
        "day", "month?month=%D9%A2%D9%A0%D9%A2%D9%A6-12",
        "day?date=%D9%A2%D9%A0%D9%A2%D9%A6-12-01", "day?date=20261201",
    ):
        assert home.client.get(f"/reports/almanac/{query}").status_code == 422, query


def test_a_month_outside_the_data_is_unknown_or_later(home: Household) -> None:
    for month in ("1900-01", "2200-12", "2019-05"):
        view = _month(home, month)
        assert {d["state"] for d in view["days"]} <= {"none", "later"}, month
        assert view["totals"]["EUR"]["out"] is None


def test_holidays_come_in_both_languages() -> None:
    found = public_holidays("FI", [2026, 2027])
    assert found[date(2027, 1, 6)] == {"fi": "Loppiainen", "en": "Epiphany"}
    assert public_holidays("SE", [2026])[date(2026, 1, 1)]["en"] == "New Year's Day"
    assert holiday_country(" fi ") == "FI" and holiday_country("") == "FI"
    with pytest.raises(ValueError, match="HOMELAB_ANALYTICS_HOLIDAY_COUNTRY"):
        holiday_country("Atlantis")


def test_a_reader_may_read_the_calendar_and_nobody_without_a_login(tmp_path: Path) -> None:
    transformation = TransformationService(DuckDBStore.memory())
    client = _build_client(
        str(tmp_path),
        users=(("reader", "reader-password", UserRole.READER),),
        reporting_service=ReportingService(transformation),
        transformation_service=transformation,
    )
    paths = ("/reports/almanac/month", "/reports/almanac/day?date=2026-12-01")
    for path in paths:
        assert client.get(path).status_code == 401, path
    login = {"username": "reader", "password": "reader-password"}
    assert client.post("/auth/login", json=login).status_code == 200
    for path in paths:
        assert client.get(path).status_code == 200, path


def test_eves_are_not_holidays_in_finland() -> None:
    found = public_holidays("FI", [2026])
    assert date(2026, 6, 19) not in found and date(2026, 12, 24) not in found
    assert date(2026, 6, 20) in found and date(2026, 12, 25) in found


def test_own_moves_come_after_payments(tmp_path: Path) -> None:
    home = Cards(tmp_path)
    home.imported(CURRENT, account="Current")
    home.imported(CARD, account="Card")
    home.imported(
        csv(("2026-11-30", "Cash", "Example Kiosk", "-1.00")), "kiosk.csv"
    )
    home.answered()
    rows = _day(home, "2026-11-30")["rows"]
    assert [row["own_move"] for row in rows] == [False, True]
