"""The month and day views: figures, scales and comparison. Pure functions.

Currencies are never summed. A figure nothing is known about is None, never
zero.
"""

from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from packages.domains.finance.pipelines.almanac_coverage import (
    NONE,
    ROWS,
    SOME,
    Account,
    FileRows,
    coverage,
    day_state,
    known_through,
    knows_all,
    knows_any,
)

#: A month's bar beyond this many times the middle month is cut.
_MONTH_SCALE = Decimal("1.4")
_ZERO = Decimal(0)

Holidays = Mapping[date, Mapping[str, str]]


@dataclass(frozen=True)
class Row:
    day: date
    account_key: str
    account_id: str
    payee: str
    amount: Decimal
    currency: str
    category: str | None
    #: Money moved between own accounts: neither income nor spending.
    own_move: bool


@dataclass(frozen=True)
class Held(FileRows):
    """``FileRows`` of one currency."""

    currency: str
    has_outgoing: bool


class Household:
    """Every account with rows, what is known of each, and in which currencies."""

    def __init__(self, held: Sequence[Held]) -> None:
        self.accounts: list[Account] = coverage(held)
        self.holders: dict[str, set[str]] = defaultdict(set)
        self.spenders: dict[str, set[str]] = defaultdict(set)
        for item in held:
            self.holders[item.currency].add(item.account_key)
            if item.has_outgoing:
                self.spenders[item.currency].add(item.account_key)
        self.currencies = sorted(self.holders)
        self.names = {account.key: account.name for account in self.accounts}


@dataclass
class Figures:
    money_in: Decimal = _ZERO
    money_out: Decimal = _ZERO
    moves_in: Decimal = _ZERO
    moves_out: Decimal = _ZERO
    moves: int = 0
    rows: int = 0

    def add(self, row: Row) -> None:
        self.rows += 1
        if row.own_move:
            self.moves += 1
            if row.amount >= 0:
                self.moves_in += row.amount
            else:
                self.moves_out -= row.amount
        elif row.amount >= 0:
            self.money_in += row.amount
        else:
            self.money_out -= row.amount

    def as_dict(self, *, known: bool = True) -> dict[str, Any]:
        money = {
            "in": self.money_in,
            "out": self.money_out,
            "moves_in": self.moves_in,
            "moves_out": self.moves_out,
        }
        counts = {"moves": self.moves, "rows": self.rows}
        if known or self.rows:
            return {**money, **counts}
        return {name: None for name in (*money, *counts)}


def shift_month(month: str, count: int) -> str:
    year, number = divmod(int(month[:4]) * 12 + int(month[5:7]) - 1 + count, 12)
    return f"{year:04d}-{number + 1:02d}"


def month_bounds(month: str) -> tuple[date, date]:
    year, number = int(month[:4]), int(month[5:7])
    return date(year, number, 1), date(year, number, monthrange(year, number)[1])


def twelve_months(today: date) -> list[str]:
    this = f"{today:%Y-%m}"
    return [shift_month(this, offset - 11) for offset in range(12)]


def needed_dates(month: str, today: date) -> tuple[date, date]:
    """The rows a month view reads: the twelve months, the month and the one before."""
    months = [*twelve_months(today), shift_month(month, -1), month]
    return month_bounds(min(months))[0], month_bounds(max(months))[1]


def middle(values: Iterable[Decimal]) -> Decimal | None:
    """The middle one; of fewer than three the largest, unless it is ten times the other."""
    found = sorted(value for value in values if value > 0)
    if len(found) > 2:
        return found[(len(found) - 1) // 2]
    if len(found) == 2 and found[1] > 10 * found[0]:
        return found[0]
    return found[-1] if found else None


def day_scale(values: Sequence[tuple[date, Decimal]]) -> Decimal | None:
    """The largest day that is at most twice the usual largest day of a month."""
    largest: dict[tuple[int, int], Decimal] = {}
    for day, value in values:
        key = (day.year, day.month)
        largest[key] = max(largest.get(key, _ZERO), value)
    usual = middle(largest.values())
    if usual is None:
        return None
    return max(value for _, value in values if value <= 2 * usual)


def _days(rows: Iterable[Row]) -> dict[date, dict[str, Figures]]:
    days: dict[date, dict[str, Figures]] = defaultdict(lambda: defaultdict(Figures))
    for row in rows:
        days[row.day][row.currency].add(row)
    return days


def _sum(rows: Iterable[Row]) -> Figures:
    total = Figures()
    for row in rows:
        total.add(row)
    return total


def has_figures(
    household: Household, month: str, today: date, currency: str, *, booked: bool
) -> bool:
    """Whether a month has sums in a currency: known on some day, or has rows.

    Only accounts that hold the currency can show a day of it.
    """
    first, last = month_bounds(month)
    holders = household.holders.get(currency, set())
    return booked or any(
        knows_any(a, first, min(last, today)) for a in household.accounts if a.key in holders
    )


def months_shown(household: Household) -> set[tuple[str, str]]:
    """Every month and currency that a known period reaches."""
    found: set[tuple[str, str]] = set()
    for account in household.accounts:
        currencies = [c for c, keys in household.holders.items() if account.key in keys]
        for period in account.periods:
            month = f"{period.start:%Y-%m}"
            while month <= f"{period.end:%Y-%m}":
                found.update((month, currency) for currency in currencies)
                month = shift_month(month, 1)
    return found


def _month(
    household: Household, rows: Sequence[Row], month: str, today: date, currency: str
) -> dict[str, Any]:
    first, last = month_bounds(month)
    until = min(last, today)
    accounts = household.accounts if first <= today else []
    whole = sum(knows_all(a, first, until) for a in accounts)
    partly = sum(knows_any(a, first, until) for a in accounts) - whole
    figures = _sum(rows).as_dict(
        known=has_figures(household, month, today, currency, booked=bool(rows))
    )
    figures["net"] = None if figures["in"] is None else figures["in"] - figures["out"]
    total = len(household.accounts)
    return {
        "month": month,
        **figures,
        "accounts_whole": whole,
        "accounts_partly": partly,
        "accounts_total": total,
        # Rows that stop on the last day do not show that the day was over.
        "complete": last < today
        and whole == total > 0
        and not any(
            p.end == last and p.basis == ROWS for a in household.accounts for p in a.periods
        ),
    }


def _comparison(
    household: Household, rows: Sequence[Row], month: str, today: date, currency: str
) -> dict[str, Any] | None:
    """Spending so far against the same days a month before.

    Only accounts known for both stretches, and named.
    """
    first, last = month_bounds(month)
    before_first, before_last = month_bounds(shift_month(month, -1))
    spenders = [a for a in household.accounts if a.key in household.spenders[currency]]
    begun = [
        (account, end)
        for account in spenders
        if (end := known_through(account, first)) is not None
        and known_through(account, before_first) is not None
    ]
    if first > today or not begun:
        return None
    to = min(last, today, *(end for _, end in begun))
    previous_to = (
        before_last
        if to == last
        else before_first.replace(day=min(to.day, before_last.day))
    )
    used = [
        account
        for account, _ in begun
        if knows_all(account, first, to) and knows_all(account, before_first, previous_to)
    ]
    if not used:
        return None
    keys = {account.key for account in used}

    def spent(start: date, end: date) -> Decimal:
        return _sum(
            r for r in rows if start <= r.day <= end and r.account_key in keys
        ).money_out

    return {
        "accounts": [account.name for account in used],
        # An account that only received still has to show the days it spent nothing.
        "all_accounts": all(
            knows_all(a, first, to) and knows_all(a, before_first, previous_to)
            for a in household.accounts
            if a.key in household.holders[currency]
        ),
        "to": to,
        "previous_to": previous_to,
        "out": spent(first, to),
        "previous_out": spent(before_first, previous_to),
    }


def _account_periods(household: Household) -> list[dict[str, Any]]:
    return [
        {
            "name": account.name,
            "periods": [
                {"from": p.start, "to": p.end, "basis": p.basis} for p in account.periods
            ],
        }
        for account in household.accounts
    ]


def _day(
    household: Household, day: date, today: date, holidays: Holidays, *, booked: bool
) -> dict[str, Any]:
    state, missing = day_state(household.accounts, day, today)
    if booked and state == NONE:
        state = SOME  # A day with bookings is never shown as one nothing is known of.
    return {
        "date": day,
        "state": state,
        "missing": [
            {
                "account": m.account,
                "known_to": m.known_to,
                "known_to_basis": m.known_to_basis,
                "known_from": m.known_from,
            }
            for m in missing
        ],
        "holiday": dict(holidays[day]) if day in holidays else None,
    }


def month_view(
    household: Household,
    rows: Sequence[Row],
    month: str,
    today: date,
    holidays: Holidays,
) -> dict[str, Any]:
    """``rows`` must hold ``needed_dates(month, today)``."""
    first, last = month_bounds(month)
    days = _days(rows)
    months = twelve_months(today)
    by_month: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for row in rows:
        by_month[(f"{row.day:%Y-%m}", row.currency)].append(row)

    view: dict[str, Any] = {
        "month": month,
        "today": today,
        "accounts": _account_periods(household),
        "currencies": household.currencies,
        "days": [
            {
                **_day(household, day, today, holidays, booked=day in days),
                "figures": {
                    currency: figures.as_dict()
                    for currency, figures in sorted(days.get(day, {}).items())
                },
            }
            for day in (first + timedelta(days=n) for n in range(last.day))
        ],
        "scales": {"day": {}, "month": {}},
        "months": {},
        "totals": {},
        "comparison": {},
    }
    window = month_bounds(months[0])[0], month_bounds(months[-1])[1]
    for currency in household.currencies:
        values = [
            (day, value)
            for day, found in days.items()
            if currency in found
            for value in (found[currency].money_in, found[currency].money_out)
        ]
        scale = day_scale([v for v in values if window[0] <= v[0] <= window[1]]) or day_scale(
            [v for v in values if first <= v[0] <= last]
        )
        if scale is not None:
            view["scales"]["day"][currency] = scale
        twelve = [
            _month(household, by_month.get((m, currency), []), m, today, currency)
            for m in months
        ]
        view["months"][currency] = twelve
        usual = middle(max(m["in"], m["out"]) for m in twelve if m["in"] is not None)
        if usual is not None:
            view["scales"]["month"][currency] = _MONTH_SCALE * usual
        total = _month(
            household, by_month.get((month, currency), []), month, today, currency
        )
        total.pop("month")
        view["totals"][currency] = total
        compared = _comparison(
            household, [r for r in rows if r.currency == currency], month, today, currency
        )
        if compared is not None:
            view["comparison"][currency] = compared
    return view


def day_view(
    household: Household,
    rows: Sequence[Row],
    day: date,
    today: date,
    holidays: Holidays,
) -> dict[str, Any]:
    """Every row of one day: largest first, own moves last."""
    found = sorted(
        (row for row in rows if row.day == day),
        key=lambda r: (r.own_move, -abs(r.amount), r.currency, r.account_key, r.payee, r.amount),
    )
    return {
        **_day(household, day, today, holidays, booked=bool(found)),
        "today": today,
        "count": len(found),
        "rows": [
            {
                "payee": r.payee,
                "account": household.names.get(r.account_key, r.account_id),
                "amount": r.amount,
                "currency": r.currency,
                "category": r.category,
                "own_move": r.own_move,
            }
            for r in found
        ],
    }
