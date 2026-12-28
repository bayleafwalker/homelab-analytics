"""How many bookings a group of equal amounts can be. Pure functions.

A row is the same as at most one of the other kind. If the other file shows every
day on which a row's partner can be, the partner is there; near the end of a file
it may be outside. ``count_bookings`` goes through every pairing that fits this.
If all give the same number of bookings in every month, one of them can be
proposed; otherwise only a person knows how many there were.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Set
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from packages.domains.finance.pipelines.booking_pairs import Booking, Side

Same = frozenset[tuple[str, str]]
#: Of a pairing: its cost, and its pairs as a linked list (row numbers, the rest).
_Best = tuple[int, tuple | None]
_OTHER_PAYEE = 1000


@dataclass(frozen=True)
class Counted:
    #: The pairing to propose, if its sums are certain.
    certain: Same | None
    #: The possible numbers of bookings, each with its likeliest pairing.
    choices: tuple[tuple[int, Same], ...]
    #: The number doesn't say in which month each of them is.
    months_open: bool


def count_bookings(
    left: list[Booking],
    right: list[Booking],
    plain: Side,
    export: Side,
    window: timedelta,
    free: Set[str],
) -> Counted:
    """``left`` are plain rows and ``right`` those of the bank, of one amount.

    ``free``: rows whose partner may already be paired with an equal one.
    """
    left = sorted(left, key=lambda row: (row.booked_at, row.payee, row.key))
    right = sorted(right, key=lambda row: (row.booked_at, row.payee, row.key))
    none = timedelta(0)
    months = sorted({f"{row.booked_at:%Y-%m}" for row in left})
    found: dict[int, _Best] = {}
    by_month: dict[str, int] = defaultdict(int)
    # The bank is later than the plain file, or the other way round.
    for before, after in ((none, window), (window, none)):

        def linked(one: Booking, other: Booking) -> bool:
            return -before <= other.booked_at - one.booked_at <= after  # noqa: B023

        must_left = [
            row.key not in free
            and export.covers(row.account, row.booked_at - before, row.booked_at + after)
            for row in left
        ]
        must_right = [
            row.key not in free
            and plain.covers(row.account, row.booked_at - after, row.booked_at + before)
            for row in right
        ]
        fits: dict[int, _Best] = {}
        # A shop's purchases are mostly posted equally late, so of the pairings
        # with one number the most even one says best which rows are left over.
        for usual in range(-before.days, after.days + 1):
            even = _pairings(left, right, linked, must_left, must_right, after, usual)
            if not even:
                break
            _keep_best(fits, even)
        _keep_best(found, fits)
        if fits and len(found) == 1:  # Else the number is open, and so are its months.
            for month in months:
                by_month[month] |= _numbers(left, right, linked, must_left, must_right, after, month)
    certain = len(found) == 1 and all(numbers.bit_count() == 1 for numbers in by_month.values())
    if not found:  # A row has no partner where it must have one: anything is possible.
        found = _pairings(
            left,
            right,
            lambda one, other: abs(other.booked_at - one.booked_at) <= window,
            [False] * len(left),
            [False] * len(right),
            window,
            0,
        )
    rows = len(left) + len(right)
    choices = tuple(
        (rows - number, _keys(left, right, found[number])) for number in sorted(found, reverse=True)
    )
    return Counted(choices[0][1] if certain else None, choices, not certain and len(months) > 1)


def _keep_best(found: dict[int, _Best], more: dict[int, _Best]) -> None:
    for number, best in more.items():
        if number not in found or best[0] < found[number][0]:
            found[number] = best


def _pairings(
    left: list[Booking],
    right: list[Booking],
    linked: Callable[[Booking, Booking], bool],
    must_left: list[bool],
    must_right: list[bool],
    after: timedelta,
    usual: int,
) -> dict[int, _Best]:
    """For each possible number of pairs the pairing nearest to ``usual`` days apart.

    Both sides are in the order of their days, and two pairs that cross can be
    uncrossed without changing which rows are paired, so one pass is enough.
    """
    states: dict[int, dict[int, _Best]] = {0: {0: (0, None)}}
    for i, one in enumerate(left):
        following: dict[int, dict[int, _Best]] = defaultdict(dict)
        j = min(states, default=0)
        while j <= max(states, default=-1):
            here = states.get(j, {})
            if here:
                if not must_left[i]:
                    _keep_best(following[j], here)
                if j < len(right) and right[j].booked_at <= one.booked_at + after:
                    other = right[j]
                    if linked(one, other):
                        cost = abs((other.booked_at - one.booked_at).days - usual)
                        cost += _OTHER_PAYEE if one.payees.isdisjoint(other.payees) else 0
                        _keep_best(
                            following[j + 1],
                            {n + 1: (c + cost, ((i, j), rest)) for n, (c, rest) in here.items()},
                        )
                    if not must_right[j]:
                        _keep_best(states.setdefault(j + 1, {}), here)
            j += 1
        states = {j: kept for j, kept in following.items() if kept}
    found: dict[int, _Best] = {}
    for j, here in states.items():
        if not any(must_right[j:]):
            _keep_best(found, here)
    return found


def _numbers(
    left: list[Booking],
    right: list[Booking],
    linked: Callable[[Booking, Booking], bool],
    must_left: list[bool],
    must_right: list[bool],
    after: timedelta,
    month: str,
) -> int:
    """How many plain rows of a month can be paired: bit n is set if n can be."""
    states = {0: 1}
    for i, one in enumerate(left):
        step = int(f"{one.booked_at:%Y-%m}" == month)
        following: dict[int, int] = defaultdict(int)
        j = min(states, default=0)
        while j <= max(states, default=-1):
            here = states.get(j, 0)
            if here:
                if not must_left[i]:
                    following[j] |= here
                if j < len(right) and right[j].booked_at <= one.booked_at + after:
                    if linked(one, right[j]):
                        following[j + 1] |= here << step
                    if not must_right[j]:
                        states[j + 1] = states.get(j + 1, 0) | here
            j += 1
        states = dict(following)
    numbers = 0
    for j, here in states.items():
        if not any(must_right[j:]):
            numbers |= here
    return numbers


def _keys(left: list[Booking], right: list[Booking], best: _Best) -> Same:
    pairs = []
    rest = best[1]
    while rest is not None:
        (i, j), rest = rest
        pairs.append((left[i].key, right[j].key))
    return frozenset(pairs)
