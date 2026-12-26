"""Which payment to an own account goes with which money in. All data is synthetic."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from packages.domains.finance.pipelines.own_number_links import Movement, pair_by_date

START = date(2026, 12, 20)


def _moves(prefix: str, *days: int) -> list[Movement]:
    return [Movement(START + timedelta(days=d), f"{prefix}{i}") for i, d in enumerate(days)]


def _days(pairs: list[tuple[Movement, Movement]]) -> list[tuple[int, int]]:
    return [((p.booked_at - START).days, (r.booked_at - START).days) for p, r in pairs]


@pytest.mark.parametrize(
    ("received", "expected"),
    [(-2, []), (-1, [(0, -1)]), (0, [(0, 0)]), (5, [(0, 5)]), (6, []), (14, [(0, 14)][:0])],
)
def test_the_money_must_arrive_from_a_day_before_to_five_days_after(
    received: int, expected: list[tuple[int, int]]
) -> None:
    assert _days(pair_by_date(_moves("p", 0), _moves("r", received))) == expected


def test_two_payments_and_two_receipts_pair_in_date_order() -> None:
    assert _days(pair_by_date(_moves("p", 3, 0), _moves("r", 4, 1))) == [(0, 1), (3, 4)]


def test_as_many_as_possible_are_paired() -> None:
    # The first receipt is in reach of both; giving it to the later one would lose a pair.
    assert _days(pair_by_date(_moves("p", 0, 2), _moves("r", 1, 7))) == [(0, 1), (2, 7)]
    # A receipt that is too early for one payment is too early for all later ones.
    assert _days(pair_by_date(_moves("p", 10, 11), _moves("r", 1, 12))) == [(10, 12)]


def test_one_receipt_serves_one_payment() -> None:
    assert _days(pair_by_date(_moves("p", 0, 1), _moves("r", 2))) == [(0, 2)]


def test_the_order_of_reading_does_not_matter() -> None:
    payments, receipts = _moves("p", 0, 0, 3), _moves("r", 1, 1, 9)
    assert pair_by_date(payments, receipts) == pair_by_date(payments[::-1], receipts[::-1])
