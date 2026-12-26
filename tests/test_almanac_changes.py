"""What History and the take-back pages are told. All data is synthetic."""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from apps.api import import_changes
from tests.take_back_support import HEADER, Household, csv

_CURRENT = csv(("2026-11-03", "Current", "Example Grocer", "-40.00"),
               ("2026-12-02", "Current", "Example Grocer", "-25.50"))
_JOINT = csv(("2026-12-01", "Joint", "Example Grocer", "-10.00"),
             ("2026-12-01", "Joint", "Example Payer", "4.00"))


@pytest.fixture
def home(tmp_path: Path) -> Household:
    household = Household(tmp_path)
    household.imported(_CURRENT, "current.csv")
    return household


def test_a_preview_names_the_account_that_leaves_and_its_days(home: Household) -> None:
    run_id = home.imported(_JOINT, "joint.csv")
    preview = home.client.get(f"/runs/{run_id}/take-back").json()
    assert (preview["accounts_gone"], preview["accounts_added"]) == (["Joint"], [])
    assert preview["days"] == [
        {"date": "2026-12-01", "currency": "EUR", "in_before": "4.0000", "in_after": "0",
         "out_before": "10.0000", "out_after": "0"}
    ]
    [month] = preview["months"]
    assert (month["known_before"], month["known_after"]) == (True, True)
    # Neither file shows the whole month; the one that leaves is named by itself.
    assert (month["missing_before"], month["missing_after"]) == (["Current", "Joint"], ["Current"])
    # Nothing was changed by looking.
    assert home.client.get(f"/runs/{run_id}/take-back").json() == preview

    assert home.take_back(run_id).status_code == 200
    back = home.client.get(f"/runs/{run_id}/bring-back").json()
    assert (back["accounts_gone"], back["accounts_added"]) == ([], ["Joint"])


def test_a_month_left_with_nothing_is_not_known(home: Household) -> None:
    home.imported(_JOINT, "joint.csv")
    [current] = [
        entry for entry in home.client.get("/runs/changes").json()["entries"]
        if entry["file_name"] == "current.csv"
    ]
    months = home.client.get(f"/runs/{current['run_id']}/take-back").json()["months"]
    november, december = months
    assert (november["month"], november["known_after"]) == ("2026-11", False)
    assert december["known_after"] is True
    # With Current gone, December is Joint's alone.
    assert december["missing_after"] == ["Joint"]


def test_history_names_the_accounts_of_each_file_and_the_clock(home: Household) -> None:
    run_id = home.imported(_JOINT, "joint.csv")
    assert home.take_back(run_id).status_code == 200
    body = home.client.get("/runs/changes").json()
    assert body["timezone"] == "UTC"
    assert {(entry["file_name"], tuple(entry["accounts"])) for entry in body["entries"]} == {
        ("current.csv", ("Current",)),
        ("joint.csv", ("Joint",)),
    }


def _file(currency: str, *rows: tuple[str, str, str]) -> bytes:
    """Rows of (date, account, amount)."""
    lines = [f"{day},{account},Example Shop,{amount},{currency},\n" for day, account, amount in rows]
    return (HEADER + "".join(lines)).encode()


def _totals(home: Household, month: str, currency: str) -> tuple[Decimal, Decimal] | None:
    """What the Now page shows; None where it says "not known"."""
    view = home.client.get(f"/reports/almanac/month?month={month}").json()
    total = view["totals"].get(currency)
    if total is None or total["in"] is None:
        return None
    return Decimal(total["in"]), Decimal(total["out"])


def _side(month: dict, side: str) -> tuple[Decimal, Decimal] | None:
    if not month[f"known_{side}"]:
        return None
    return Decimal(month[f"income_{side}"]), Decimal(month[f"expense_{side}"])


def test_a_month_no_account_of_the_currency_shows_is_not_known(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.imported(_file("EUR", ("2026-11-01", "Current", "-10"), ("2026-12-20", "Current", "-20")))
    home.imported(_file("SEK", ("2026-11-01", "Krona", "-100"), ("2026-11-20", "Krona", "-100")),
                  "krona-nov.csv")
    december = home.imported(
        _file("SEK", ("2026-12-01", "Krona", "-300"), ("2026-12-20", "Krona", "-300")),
        "krona-dec.csv",
    )
    months = home.client.get(f"/runs/{december}/take-back").json()["months"]
    [month] = [m for m in months if (m["month"], m["currency"]) == ("2026-12", "SEK")]
    assert (month["known_before"], month["known_after"]) == (True, False)


@pytest.mark.parametrize("longer", [False, True])
def test_a_booking_after_the_landing_day_is_listed_when_it_leaves(
    tmp_path: Path, longer: bool
) -> None:
    home = Household(tmp_path)
    home.imported(_file("EUR", ("2026-11-01", "Current", "-10")), "current.csv")
    early = [("2026-10-01", "Joint", "-1")] if longer else []
    ahead = home.imported(_file("EUR", *early, ("2099-01-02", "Joint", "-700")), "ahead.csv")
    months = home.client.get(f"/runs/{ahead}/take-back").json()["months"]
    [month] = [m for m in months if m["month"] == "2099-01"]
    assert (month["known_before"], month["known_after"]) == (True, False)
    assert Decimal(month["expense_before"]) == 700


_ACCOUNTS = {"Current": "EUR", "Savings": "EUR", "Krona": "SEK", "Purse": "SEK"}
_MONTHS = ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12", "2099-01")


def _random_file(chance: random.Random, number: int) -> tuple[str, bytes]:
    account = chance.choice(list(_ACCOUNTS))
    month = chance.choice((8, 9, 10, 11))
    start = date(2026, month, 1)
    rows = [
        (
            (start + timedelta(days=chance.randrange(50))).isoformat(),
            account,
            f"{chance.choice((-1, -1, 1)) * (number * 100 + n + 1)}",
        )
        for n in range(chance.randrange(1, 3))
    ]
    if chance.random() < 0.25:
        rows.append(("2099-01-02", account, f"-{number * 100 + 50}"))
    name = f"file{number}.csv"
    if chance.random() < 0.6:
        end = start + timedelta(days=chance.choice((49, 80)))
        name = f"file{number}-{start:%Y%m%d}-{end:%Y%m%d}.csv"
    return name, _file(_ACCOUNTS[account], *rows)


def _preview_equals_the_month_views(home: Household, run_id: str, action: str) -> None:
    months = {
        (m["month"], m["currency"]): m
        for m in home.client.get(f"/runs/{run_id}/{action}").json()["months"]
    }
    asked = [(month, currency) for month in _MONTHS for currency in ("EUR", "SEK")]
    before = {key: _totals(home, *key) for key in asked}
    change = home.take_back if action == "take-back" else home.bring_back
    assert change(run_id).status_code == 200
    for key in asked:
        after = _totals(home, *key)
        if key in months:
            assert _side(months[key], "before") == before[key], (action, key)
            assert _side(months[key], "after") == after, (action, key)
        else:
            assert before[key] == after, (action, key)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_a_preview_says_what_the_month_view_then_says(tmp_path: Path, seed: int) -> None:
    chance = random.Random(seed)
    home = Household(tmp_path)
    runs = [home.imported(content, name) for name, content in
            (_random_file(chance, number) for number in range(1, 6))]
    out: list[str] = []
    for _ in range(5):
        if out and chance.random() < 0.3:
            run_id = out.pop(chance.randrange(len(out)))
            _preview_equals_the_month_views(home, run_id, "bring-back")
        else:
            run_id = chance.choice([run for run in runs if run not in out])
            _preview_equals_the_month_views(home, run_id, "take-back")
            out.append(run_id)


def test_history_says_how_much_it_leaves_out(
    home: Household, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_id = home.imported(_JOINT, "joint.csv")
    assert home.client.get("/runs/changes").json()["total"] == 2
    monkeypatch.setattr(import_changes, "_HISTORY_LIMIT", 1)
    body = home.client.get("/runs/changes").json()
    assert (len(body["entries"]), body["total"]) == (1, 2)
    assert home.client.get(f"/runs/{run_id}").json()["timezone"] == "UTC"
