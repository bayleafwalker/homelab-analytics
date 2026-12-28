"""Whether the dates alone say which equal amounts are in both kinds of files. Pure.

A row is the same as at most one of the other kind. If the other file shows every
day on which a row's partner can be, the partner is there; near the end of a file
it may be outside. ``shared_rows`` goes through every pairing that fits this. Only
if all of them leave the same rows without a partner may one be proposed: a wrong
row left over could be paired with a booking of a file that is loaded later.
"""

from __future__ import annotations

from collections.abc import Set
from datetime import timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from packages.domains.finance.pipelines.booking_pairs import Booking, Side


def shared_rows(
    left: list[Booking],
    right: list[Booking],
    plain: Side,
    export: Side,
    window: timedelta,
    free: Set[str],
) -> list[tuple[Booking, Booking]] | None:
    """The rows that are in both, each with a partner; None if they are not certain.

    ``left`` are plain rows and ``right`` those of the bank, of one amount, each
    with one day. ``free``: rows whose partner may already be paired with an equal one.
    """
    left = sorted(left, key=lambda row: (row.booked_at, row.payee, row.key))
    right = sorted(right, key=lambda row: (row.booked_at, row.payee, row.key))
    none = timedelta(0)
    found: set[int] = set()
    # The bank is later than the plain file, or the other way round.
    for before, after in ((none, window), (window, none)):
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
        found |= _least_and_most(left, right, must_left, must_right, before, after)
    if len(found) != 1:
        return None
    [paired] = found
    # Partners in the order of their days are never further apart than others.
    ones = [row for i, row in enumerate(left) if paired >> i & 1]
    others = [row for j, row in enumerate(right) if paired >> (len(left) + j) & 1]
    return list(zip(ones, others, strict=True))


def _least_and_most(
    left: list[Booking],
    right: list[Booking],
    must_left: list[bool],
    must_right: list[bool],
    before: timedelta,
    after: timedelta,
) -> set[int]:
    """The paired rows as a number with one bit each: the least and the greatest.

    They are equal only if every pairing has the same rows. Both sides are in the
    order of their days, and two pairs that cross can be uncrossed without
    changing which rows are paired, so one pass is enough.
    """
    # By how many rows of the right are behind: the least and the greatest so far.
    states: dict[int, tuple[int, int]] = {0: (0, 0)}

    def reach(to: dict[int, tuple[int, int]], j: int, low: int, high: int) -> None:
        known = to.get(j, (low, high))
        to[j] = min(known[0], low), max(known[1], high)

    for i, one in enumerate(left):
        following: dict[int, tuple[int, int]] = {}
        j = min(states, default=0)
        while j <= max(states, default=-1):
            if j in states:
                low, high = states[j]
                if not must_left[i]:
                    reach(following, j, low, high)
                if j < len(right) and right[j].booked_at <= one.booked_at + after:
                    if right[j].booked_at >= one.booked_at - before:
                        pair = 1 << i | 1 << (len(left) + j)
                        reach(following, j + 1, low | pair, high | pair)
                    if not must_right[j]:
                        reach(states, j + 1, low, high)
            j += 1
        states = following
    return {
        paired for j, both in states.items() if not any(must_right[j:]) for paired in both
    }
