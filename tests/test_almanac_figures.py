"""The arithmetic of the month and day views, on invented households."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from packages.domains.finance.pipelines.almanac_coverage import stated_period
from packages.domains.finance.pipelines.almanac_figures import (
    Held,
    Household,
    Row,
    day_scale,
    day_view,
    middle,
    month_view,
    needed_dates,
)

D = date.fromisoformat
TODAY = D("2026-12-26")
#: A landing day late enough to cut nothing off.
_LATE = D("2027-06-01")


def _row(
    day: str,
    amount: str,
    account: str = "Current",
    currency: str = "EUR",
    own: bool = False,
    payee: str = "Grocer",
) -> Row:
    return Row(D(day), account.lower(), account, payee, Decimal(amount), currency, None, own)


def _household(
    ends: dict[str, str], rows: list[Row], start: str = "2025-01-01"
) -> Household:
    """One file per account and currency, known from ``start`` to its end."""
    held = []
    for index, (account, end) in enumerate(ends.items()):
        currencies = {r.currency for r in rows if r.account_id == account} or {"EUR"}
        for currency in sorted(currencies):
            spends = any(
                r.amount < 0 for r in rows
                if r.account_id == account and r.currency == currency
            )
            held.append(
                Held(str(index), account.lower(), account, D(start), D(end), None, _LATE, currency, spends)
            )
    return Household(held)


def _view(household: Household, rows: list[Row], month: str, today: date = TODAY) -> dict:
    first, last = needed_dates(month, today)
    return month_view(
        household, [r for r in rows if first <= r.day <= last], month, today, {}
    )


def _day(view: dict, day: str) -> dict:
    return view["days"][int(day[8:]) - 1]


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([], None),
        (["0"], None),
        (["5"], "5"),
        (["5", "40"], "40"),
        (["5", "51"], "5"),
        (["3", "900", "4"], "4"),
        (["1", "2", "3", "4"], "2"),
    ],
)
def test_the_middle_one(values: list[str], expected: str | None) -> None:
    assert middle([Decimal(v) for v in values]) == (
        None if expected is None else Decimal(expected)
    )


def test_one_huge_day_does_not_set_the_scale() -> None:
    usual = [(D(f"2026-{m:02d}-03"), Decimal(100 + m)) for m in range(1, 12)]
    salary_and_extra = (D("2026-11-25"), Decimal(150))
    assert day_scale([*usual, salary_and_extra]) == Decimal(150)
    assert day_scale([*usual, salary_and_extra, (D("2026-12-03"), Decimal(48000))]) == 150


def test_a_day_with_only_an_own_move_is_not_an_empty_day() -> None:
    rows = [_row("2026-12-03", "-200", own=True), _row("2026-12-05", "-10")]
    view = _view(_household({"Current": "2026-12-18"}, rows), rows, "2026-12")
    moved = _day(view, "2026-12-03")["figures"]["EUR"]
    assert (moved["in"], moved["out"], moved["moves"], moved["moves_out"], moved["rows"]) == (
        0, 0, 1, Decimal(200), 1,
    )
    assert _day(view, "2026-12-04")["figures"] == {}
    assert view["totals"]["EUR"]["out"] == Decimal(10)


def test_currencies_are_never_summed() -> None:
    rows = [_row("2026-12-03", "-10"), _row("2026-12-03", "-99", currency="SEK"),
            _row("2026-12-03", "40", currency="SEK")]
    view = _view(_household({"Current": "2026-12-18"}, rows), rows, "2026-12")
    assert view["currencies"] == ["EUR", "SEK"]
    day = _day(view, "2026-12-03")["figures"]
    assert (day["EUR"]["out"], day["EUR"]["in"], day["SEK"]["out"], day["SEK"]["in"]) == (
        10, 0, 99, 40,
    )
    assert (view["totals"]["EUR"]["net"], view["totals"]["SEK"]["net"]) == (-10, -59)


def test_a_month_no_account_of_that_currency_knows_has_no_figure() -> None:
    rows = [_row("2026-12-03", "-10"), _row("2025-06-03", "-99", "Sweden", "SEK")]
    household = _household({"Current": "2026-12-18", "Sweden": "2025-06-30"}, rows)
    view = _view(household, rows, "2026-12")
    assert (view["totals"]["SEK"]["in"], view["totals"]["SEK"]["out"]) == (None, None)
    assert view["totals"]["SEK"]["net"] is None
    assert view["totals"]["EUR"]["out"] == 10


def test_an_empty_install_has_no_figures() -> None:
    view = _view(Household([]), [], "2026-12")
    assert (view["accounts"], view["currencies"], view["totals"], view["months"]) == (
        [], [], {}, {},
    )
    assert {d["state"] for d in view["days"]} == {"none", "later"}
    assert all(d["figures"] == {} and d["missing"] == [] for d in view["days"])
    assert view["comparison"] == {} and view["scales"] == {"day": {}, "month": {}}


def test_a_month_is_complete_only_when_it_is_over_and_every_account_knows_it() -> None:
    rows = [_row("2026-10-03", "-10"), _row("2026-10-04", "-20", "Joint")]
    household = _household({"Current": "2026-12-25", "Joint": "2026-11-10"}, rows)
    months = {m["month"]: m for m in _view(household, rows, "2026-12")["months"]["EUR"]}
    assert len(months) == 12 and min(months) == "2026-01"
    state = {
        k: (m["accounts_whole"], m["accounts_partly"], m["accounts_total"], m["complete"])
        for k, m in months.items()
    }
    assert state["2026-10"] == (2, 0, 2, True)
    assert state["2026-11"] == (1, 1, 2, False)
    assert state["2026-12"] == (0, 1, 2, False)
    rows_today = [*rows, _row("2026-12-26", "-1")]
    household = _household({"Current": "2026-12-26"}, rows_today)
    this_month = _view(household, rows_today, "2026-12")["totals"]["EUR"]
    assert (this_month["accounts_whole"], this_month["complete"]) == (1, False)


def test_months_nothing_is_known_about_have_no_figure_and_no_part_in_the_scale() -> None:
    rows = [_row("2026-11-03", "-100"), _row("2026-12-03", "-10")]
    view = _view(_household({"Current": "2026-12-18"}, rows, "2026-11-01"), rows, "2026-12")
    months = {m["month"]: m for m in view["months"]["EUR"]}
    assert (months["2026-10"]["in"], months["2026-10"]["out"]) == (None, None)
    assert (months["2026-11"]["in"], months["2026-11"]["out"]) == (0, 100)
    assert view["scales"]["month"]["EUR"] == Decimal("140.0")


def test_a_later_month_is_all_not_here_and_a_distant_one_unknown() -> None:
    rows = [_row("2026-12-03", "-10")]
    household = _household({"Current": "2026-12-18"}, rows)
    later = _view(household, rows, "2027-02")
    assert {d["state"] for d in later["days"]} == {"later"} and len(later["days"]) == 28
    assert later["totals"]["EUR"]["out"] is None and later["comparison"] == {}
    before = _view(household, rows, "2019-02")
    assert {d["state"] for d in before["days"]} == {"none"}
    assert before["days"][0]["missing"][0]["known_from"] == D("2025-01-01")
    assert before["totals"]["EUR"]["in"] is None


def test_the_year_change_and_past_months() -> None:
    rows = [_row("2025-12-31", "-10"), _row("2026-01-01", "-20")]
    household = _household({"Current": "2026-12-18"}, rows)
    assert _view(household, rows, "2025-12")["totals"]["EUR"]["out"] == 10
    assert _view(household, rows, "2026-01")["totals"]["EUR"]["out"] == 20
    compared = _view(household, rows, "2026-01")["comparison"]["EUR"]
    assert (compared["out"], compared["previous_out"], compared["to"], compared["previous_to"]) == (
        20, 10, D("2026-01-31"), D("2025-12-31"),
    )


def _spending(account: str, amount: str) -> list[Row]:
    return [
        _row(f"2026-{m:02d}-02", amount, account) for m in (11, 12)
    ]


def test_the_comparison_uses_accounts_known_for_both_stretches_and_names_them() -> None:
    rows = [*_spending("Current", "-10"), *_spending("Joint", "-7"),
            _row("2026-11-20", "-500")]
    household = _household({"Current": "2026-12-18", "Joint": "2026-11-30"}, rows)
    compared = _view(household, rows, "2026-12")["comparison"]["EUR"]
    assert compared == {
        "accounts": ["Current"], "all_accounts": False,
        "to": D("2026-12-18"), "previous_to": D("2026-11-18"),
        "out": Decimal(10), "previous_out": Decimal(10),
    }
    later = _household({"Current": "2026-12-18", "Joint": "2026-12-23"}, rows)
    compared = _view(later, rows, "2026-12")["comparison"]["EUR"]
    assert (compared["accounts"], compared["all_accounts"], compared["to"], compared["out"]) == (
        ["Current", "Joint"], True, D("2026-12-18"), Decimal(17),
    )


@pytest.mark.parametrize(
    "ends", [{"Current": "2026-11-30"}, {}], ids=["nothing this month", "no account"]
)
def test_the_comparison_is_absent_without_such_an_account(ends: dict[str, str]) -> None:
    rows = _spending("Current", "-10")[:1] if ends else []
    assert _view(_household(ends, rows), rows, "2026-12")["comparison"] == {}


def test_the_comparison_leaves_out_an_account_that_never_spends() -> None:
    rows = [*_spending("Current", "-10"), _row("2026-03-02", "5", "Savings")]
    household = _household({"Current": "2026-12-18", "Savings": "2026-12-02"}, rows)
    compared = _view(household, rows, "2026-12")["comparison"]["EUR"]
    assert (compared["accounts"], compared["to"]) == (["Current"], D("2026-12-18"))


def test_handover_now_after_joint_is_brought_in() -> None:
    rows = [_row("2026-12-18", "-5"), _row("2026-12-23", "-6", "Joint")]
    household = _household({"Current": "2026-12-18", "Joint": "2026-12-23"}, rows)
    view = _view(household, rows, "2026-12")
    states = [d["state"] for d in view["days"]]
    assert states == ["known"] * 18 + ["some"] * 5 + ["none"] * 3 + ["later"] * 5
    assert _day(view, "2026-12-22")["figures"] == {}
    (missing,) = _day(view, "2026-12-22")["missing"]
    assert (missing["account"], missing["known_to"]) == ("Current", D("2026-12-18"))


def test_the_periods_and_basis_of_every_account_are_told() -> None:
    household = Household(
        [Held("1", "current", "Current", D("2026-01-05"), D("2026-01-20"),
              stated_period("x20260101-20260131.csv"), D("2026-02-02"), "EUR", True)]
    )
    (account,) = _view(household, [], "2026-01")["accounts"]
    assert account == {
        "name": "Current",
        "periods": [{"from": D("2026-01-01"), "to": D("2026-01-31"), "basis": "stated"}],
    }


def test_the_rows_of_a_day_largest_first_own_moves_last() -> None:
    rows = [
        _row("2026-12-03", "-5", payee="B"),
        _row("2026-12-03", "-500", own=True, payee="Own"),
        _row("2026-12-03", "40", payee="A"),
        _row("2026-12-04", "-1"),
    ]
    view = day_view(_household({"Current": "2026-12-18"}, rows), rows, D("2026-12-03"), TODAY, {})
    assert (view["count"], view["state"]) == (3, "known")
    assert [(r["payee"], r["amount"], r["own_move"]) for r in view["rows"]] == [
        ("A", 40, False), ("B", -5, False), ("Own", -500, True),
    ]


def test_the_rows_needed_cover_the_twelve_months_and_the_compared_one() -> None:
    assert needed_dates("2026-12", TODAY) == (D("2026-01-01"), D("2026-12-31"))
    first, last = needed_dates("2024-03", TODAY)
    assert first == D("2024-02-01") and last == D("2026-12-31")
    assert needed_dates("2027-03", TODAY)[1] == D("2027-03-31")


def test_a_gap_in_the_previous_stretch_leaves_an_account_out() -> None:
    rows = [*_spending("Current", "-10"), *_spending("Joint", "-7")]
    household = Household(
        [
            Held("1", "current", "Current", D("2026-11-01"), D("2026-12-18"), None, _LATE, "EUR", True),
            Held("2", "joint", "Joint", D("2026-11-01"), D("2026-11-05"), None, _LATE, "EUR", True),
            Held("3", "joint", "Joint", D("2026-11-20"), D("2026-12-18"), None, _LATE, "EUR", True),
        ]
    )
    assert _view(household, rows, "2026-12")["comparison"]["EUR"]["accounts"] == ["Current"]


def test_a_whole_month_is_compared_with_the_whole_month_before() -> None:
    rows = [_row("2026-10-31", "-9"), _row("2026-11-03", "-10")]
    household = _household({"Current": "2026-12-18"}, rows)
    compared = _view(household, rows, "2026-11")["comparison"]["EUR"]
    assert (compared["previous_to"], compared["previous_out"]) == (D("2026-10-31"), 9)


def test_a_day_with_a_booking_no_file_had_seen_is_partly_known() -> None:
    rows = [_row("2026-12-01", "-1"), _row("2026-12-20", "-700")]
    household = Household(
        [Held("1", "current", "Current", D("2026-12-01"), D("2026-12-20"), None,
              D("2026-12-10"), "EUR", True)]
    )
    view = _view(household, rows, "2026-12")
    assert [_day(view, f"2026-12-{d:02d}")["state"] for d in (9, 10, 20)] == [
        "known", "none", "some",
    ]
    assert _day(view, "2026-12-20")["figures"]["EUR"]["out"] == 700
    assert day_view(household, rows, D("2026-12-20"), TODAY, {})["state"] == "some"


def test_a_month_that_ends_where_the_rows_end_is_not_complete() -> None:
    rows = [_row("2026-11-30", "-1")]
    ends_at_its_rows = _household({"Current": "2026-11-30"}, rows)
    assert _view(ends_at_its_rows, rows, "2026-11")["totals"]["EUR"]["complete"] is False
    stated = Household(
        [Held("1", "current", "Current", D("2026-11-30"), D("2026-11-30"),
              stated_period("a20261101-20261130.csv"), D("2026-12-05"), "EUR", True)]
    )
    assert _view(stated, rows, "2026-11")["totals"]["EUR"]["complete"] is True


def test_all_accounts_means_every_account() -> None:
    rows = [_row("2026-11-02", "-10"), _row("2026-12-02", "-20"),
            _row("2026-11-03", "5", "Savings")]
    household = Household(
        [
            Held("1", "current", "Current", D("2026-11-01"), D("2026-12-18"), None, _LATE,
                 "EUR", True),
            Held("2", "savings", "Savings", D("2026-11-01"), D("2026-12-05"), None, _LATE,
                 "EUR", False),
        ]
    )
    compared = _view(household, rows, "2026-12")["comparison"]["EUR"]
    assert (compared["all_accounts"], compared["accounts"]) == (False, ["Current"])
    # Once Savings shows both stretches too, it is all of them.
    both = Household(
        [
            Held(run, key, name, D("2026-11-01"), D("2026-12-18"), None, _LATE, "EUR", spends)
            for run, key, name, spends in (
                ("1", "current", "Current", True), ("2", "savings", "Savings", False))
        ]
    )
    assert _view(both, rows, "2026-12")["comparison"]["EUR"]["all_accounts"] is True
    # The page speaks of every account, so one in another currency counts too.
    krona = Household(
        [
            Held("1", "current", "Current", D("2026-11-01"), D("2026-12-18"), None, _LATE,
                 "EUR", True),
            Held("2", "krona", "Krona", D("2026-11-01"), D("2026-11-20"), None, _LATE,
                 "SEK", True),
        ]
    )
    compared = _view(krona, rows, "2026-12")["comparison"]["EUR"]
    assert (compared["all_accounts"], compared["accounts"]) == (False, ["Current"])
