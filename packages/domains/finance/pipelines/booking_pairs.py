"""Which bookings of a bank export and of plain files are the same. Pure functions.

A bank export gives every booking a reference, a plain file does not, so the two
kinds are compared by account, currency, amount, date and payee. Within a kind
nothing is compared: there the same row has the same key.

A pair is only made when it is sure. Everything else is a question, and until it
is answered both bookings count. The result depends on the files that count and
on the answers, never on the order in which either arrived, so undoing one is
working it out again without it.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from packages.domains.finance.pipelines.booking_counts import count_bookings

#: Covers a purchase on a Thursday that is posted after a long weekend.
WINDOW_DAYS = 5
_WINDOW = timedelta(days=WINDOW_DAYS)
_WINDOW_DAYS = [timedelta(days=n) for n in range(-WINDOW_DAYS, WINDOW_DAYS + 1)]

SAME_REFERENCE = "same_reference"
SAME_DAY = "same_day"
#: As above, but both files end so near that they could be two bookings. Rare, so
#: it isn't asked, but shown.
SAME_DAY_NEAR_END = "same_day_near_end"
NEAR_DAY = "near_day"
ANSWERED = "answered"


def plain_text(value: str) -> str:
    """Case and spacing say nothing about who or what is meant."""
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def stored_amount(amount: Decimal) -> Decimal:
    """As the warehouse stores it, so that a file's row and its stored row are equal."""
    if not amount.is_finite():
        return amount  # An earlier release let one in; it is equal to nothing here.
    return amount.quantize(Decimal("0.0001"), ROUND_HALF_UP) + 0  # Never minus zero.


def amount_text(amount: Decimal) -> str:
    """-10, -10.0 and -10.00 are one amount: at least two decimals, no more zeros."""
    whole, _, decimals = f"{stored_amount(amount):f}".partition(".")
    return f"{whole}.{decimals.rstrip('0').ljust(2, '0')}"


def repeated_key(key: str, occurrence: int) -> str:
    """The key of the nth equal row of one file; two equal purchases are two."""
    if occurrence == 1:
        return key
    return hashlib.sha256(f"{key}|{occurrence}".encode()).hexdigest()[:16]


@dataclass(frozen=True, order=True)
class Booking:
    booked_at: date
    key: str
    account: str
    currency: str
    amount: Decimal
    payee: str
    #: A plain file's row with a reference of the file's own.
    own_reference: bool = False
    #: The other days and payees that files of its kind give for the same key: a
    #: bank can write a booking differently in a later export.
    more_days: frozenset[date] = field(default=frozenset(), compare=False)
    more_payees: frozenset[str] = field(default=frozenset(), compare=False)

    @property
    def days(self) -> frozenset[date]:
        return self.more_days | {self.booked_at}

    @property
    def payees(self) -> frozenset[str]:
        return self.more_payees | {self.payee}


@dataclass(frozen=True)
class Period:
    """The first and last booking of one account in one file."""

    account: str
    first: date
    last: date


@dataclass(frozen=True)
class Side:
    """All files of one kind that count."""

    bookings: dict[str, Booking]
    periods: frozenset[Period]

    def covers(self, account: str, first: date, last: date) -> bool:
        """Whether one file shows all of these days."""
        return any(p.account == account and p.first <= first and last <= p.last for p in self.periods)


@dataclass(frozen=True)
class Pair:
    plain: str
    export: str
    why: str


@dataclass(frozen=True)
class Doubt:
    """Bookings that may be the same, and nothing says which."""

    #: Every (plain, export) that is possible.
    options: frozenset[tuple[str, str]]
    #: What to propose, one to one. None if the number of bookings isn't certain.
    suggested: frozenset[tuple[str, str]] | None
    #: The numbers of bookings that these rows can be, each with its pairs.
    choices: tuple[tuple[int, frozenset[tuple[str, str]]], ...] = ()
    #: Even the right number leaves open in which month each booking is.
    months_open: bool = False


@dataclass(frozen=True)
class Pairing:
    pairs: tuple[Pair, ...]
    doubts: tuple[Doubt, ...]


def side_of(files: Iterable[Iterable[Booking]]) -> Side:
    """What the files show together, whatever order they come in."""
    found: dict[str, list[Booking]] = defaultdict(list)
    periods = set()
    for rows in files:
        days: dict[str, list[date]] = defaultdict(list)
        for row in rows:
            found[row.key].append(row)
            days[row.account].append(row.booked_at)
        periods |= {Period(account, min(seen), max(seen)) for account, seen in days.items()}
    return Side({key: _merged(rows) for key, rows in found.items()}, frozenset(periods))


def _merged(rows: list[Booking]) -> Booking:
    if len(rows) == 1:
        return rows[0]
    return replace(
        min(rows, key=lambda row: (row.booked_at, row.payee, row.account, row.currency, row.amount)),
        more_days=frozenset(row.booked_at for row in rows),
        more_payees=frozenset(row.payee for row in rows),
    )


def days_apart(one: Booking, other: Booking) -> int:
    return min(abs(a - b).days for a in one.days for b in other.days)


Edges = dict[str, list[Booking]]


def pair_bookings(
    plain: Side, export: Side, answers: Mapping[tuple[str, str], bool]
) -> Pairing:
    """``answers`` says of (plain, export) whether they are the same booking."""
    pairs = [
        Pair(key, key, SAME_REFERENCE)
        for key in sorted(plain.bookings.keys() & export.bookings.keys())
    ]
    used = {pair.plain for pair in pairs}
    groups: dict[tuple, tuple[list[Booking], list[Booking]]] = defaultdict(lambda: ([], []))
    for number, side in enumerate((plain, export)):
        for row in side.bookings.values():
            if row.key not in used:
                groups[row.account, row.currency, row.amount][number].append(row)
    doubts: list[Doubt] = []
    for left, right in groups.values():
        if left and right:
            found = _pair_equal_amounts(sorted(left), sorted(right), plain, export, answers)
            pairs += found.pairs
            doubts += found.doubts
    return Pairing(tuple(pairs), tuple(sorted(doubts, key=lambda d: sorted(d.options))))


def _pair_equal_amounts(
    left: list[Booking],
    right: list[Booking],
    plain: Side,
    export: Side,
    answers: Mapping[tuple[str, str], bool],
) -> Pairing:
    pairs: list[Pair] = []
    # What a person said goes first. A booking said to be two others is only the
    # first of them; the other stays open.
    taken: set[str] = set()
    everything = [*left, *right]
    here = {row.key for row in everything}
    free: set[str] = set()
    for (one, other), same in sorted(answers.items()):
        if same and {one, other} <= here - taken:
            pairs.append(Pair(one, other, ANSWERED))
            taken |= {one, other}
    left = [row for row in left if row.key not in taken]
    right = [row for row in right if row.key not in taken]

    def possible(one: Booking, other: Booking) -> bool:
        return answers.get((one.key, other.key)) is not False

    # The sure pairs of the whole group first, so that a weak match never takes
    # a booking that another row matches better.
    def same_payee(one: Booking, other: Booking) -> bool:
        return (
            not one.own_reference
            and not one.payees.isdisjoint(other.payees)
            and possible(one, other)
        )

    for ones, others in _clusters(left, right, same_payee):
        payees = frozenset().union(*(row.payees for row in (*ones, *others)))
        repeats = any(
            sum(not row.payees.isdisjoint(payees) for row in rows) > 1 for rows in (left, right)
        )
        sure = _sure_pairs(ones, others, same_payee, plain, export, repeats=repeats)
        if sure is not None:
            pairs += sure
            taken |= {key for pair in sure for key in (pair.plain, pair.export)}
            free |= {row.key for row in (*ones, *others)}
    # Of two equal rows either can be the one that is left over here.
    said = {key for pair in pairs if pair.why == ANSWERED for key in (pair.plain, pair.export)}
    answered = [row for row in everything if row.key in said]
    left = [row for row in left if row.key not in taken]
    right = [row for row in right if row.key not in taken]
    free |= {
        row.key
        for row in (*left, *right)
        if any(days_apart(row, other) <= 2 * WINDOW_DAYS for other in answered)
    }

    doubts = []
    for ones, others in _clusters(left, right, possible):
        edges = _edges(ones, others, possible)
        options = frozenset((one, other.key) for one, found in edges.items() for other in found)
        # A pair that was ruled out, or a row with two dates: ask one by one.
        plain_case = all(len(row.days) == 1 for row in (*ones, *others)) and all(
            possible(one, other) for one in ones for other in others
        )
        if not plain_case:
            doubts.append(Doubt(options, None))
            continue
        counted = count_bookings(ones, others, plain, export, _WINDOW, free)
        nearest = _nearest(ones, others, possible)
        months = {one.key: f"{one.booked_at:%Y-%m}" for one in ones}
        same_sums = counted.certain is not None and Counter(
            months[one] for one, _ in counted.certain
        ) == Counter(months[one] for one, _ in nearest)
        doubts.append(Doubt(options, nearest if same_sums else counted.certain, counted.choices, counted.months_open))
    return Pairing(tuple(pairs), tuple(doubts))


def _edges(
    left: list[Booking], right: list[Booking], linked: Callable[[Booking, Booking], bool]
) -> Edges:
    """What each may be the same as: at most some days away, and linked."""
    by_day: dict[date, list[Booking]] = defaultdict(list)
    for other in right:
        for day in other.days:
            by_day[day].append(other)
    return {
        one.key: list(
            {
                other.key: other
                for day in _WINDOW_DAYS
                for start in sorted(one.days)
                for other in by_day.get(start + day, ())
                if linked(one, other)
            }.values()
        )
        for one in left
    }


def _clusters(
    left: list[Booking], right: list[Booking], linked: Callable[[Booking, Booking], bool]
) -> list[tuple[list[Booking], list[Booking]]]:
    """The groups in which one pairing can affect another; lone rows are left out."""
    edges = _edges(left, right, linked)
    back: dict[str, list[Booking]] = defaultdict(list)
    for one in left:
        for other in edges[one.key]:
            back[other.key].append(one)
    seen: set[str] = set()
    found = []
    for start in left:
        if start.key in seen or not edges[start.key]:
            continue
        ones, others, waiting = [], [], [start]
        seen.add(start.key)
        while waiting:
            one = waiting.pop()
            ones.append(one)
            for other in edges[one.key]:
                if other.key in seen:
                    continue
                seen.add(other.key)
                others.append(other)
                for next_one in back[other.key]:
                    if next_one.key not in seen:
                        seen.add(next_one.key)
                        waiting.append(next_one)
        found.append((sorted(ones), sorted(others)))
    return found


def _sure_pairs(
    left: list[Booking],
    right: list[Booking],
    linked: Callable[[Booking, Booking], bool],
    plain: Side,
    export: Side,
    *,
    repeats: bool,
) -> list[Pair] | None:
    """The pairs of one payee's equal amounts, or None if they are not certain.

    ``repeats``: the payee has this amount again somewhere in these files.
    """
    whole = _one_file_is_whole(left, right, plain, export)
    if repeats and not whole:
        return None
    pairs = []
    rest_left = []
    taken: set[str] = set()
    edges = _edges(left, right, linked)
    for one in left:
        match = next(
            (o for o in edges[one.key] if not o.days.isdisjoint(one.days) and o.key not in taken),
            None,
        )
        if match is None:
            rest_left.append(one)
        else:
            taken.add(match.key)
            pairs.append(Pair(one.key, match.key, SAME_DAY if whole else SAME_DAY_NEAR_END))
    rest_right = [other for other in right if other.key not in taken]
    for ones, others in _clusters(rest_left, rest_right, linked):
        if len(ones) != 1 or len(others) != 1:
            return None
        [one], [other] = ones, others
        # Near the end of a file a second purchase looks the same as a booking
        # that was posted later: its own partner may be just outside the file.
        both = one.days | other.days
        shown = min(both) - _WINDOW, max(both) + _WINDOW
        if not (export.covers(one.account, *shown) and plain.covers(other.account, *shown)):
            return None
        pairs.append(Pair(one.key, other.key, NEAR_DAY))
    # If more could be paired by undoing a pair of one day, the days are shifted.
    return pairs if len(pairs) == len(_as_many_as_possible(left, edges)) else None


def _one_file_is_whole(
    left: list[Booking], right: list[Booking], plain: Side, export: Side
) -> bool:
    """Whether every partner on one side would be visible, posted later or earlier.

    A booking whose partner falls outside the other kind's files looks like the
    partner of the next one. If neither side is whole, two equal days prove nothing.
    """

    def visible(rows: list[Booking], other: Side, before: timedelta, after: timedelta) -> bool:
        return all(
            other.covers(row.account, min(row.days) - before, max(row.days) + after) for row in rows
        )

    none = timedelta(0)
    return all(
        visible(left, export, before, after) or visible(right, plain, after, before)
        for before, after in ((none, _WINDOW), (_WINDOW, none))
    )


def _as_many_as_possible(left: list[Booking], edges: Edges) -> dict[str, str]:
    """export key -> plain key, one to one."""
    partner: dict[str, str] = {}
    of: dict[str, str] = {}
    for one in left:
        # The shortest way to a free booking by moving earlier pairs along.
        came_from: dict[str, str] = {}
        waiting = [one.key]
        free = None
        for key in waiting:
            for other in edges[key]:
                if other.key in came_from:
                    continue
                came_from[other.key] = key
                if other.key not in partner:
                    free = other.key
                    break
                waiting.append(partner[other.key])
            if free is not None:
                break
        while free is not None:
            key = came_from[free]
            partner[free], of[key], free = key, free, of.get(key)
    return partner


def _nearest(
    left: list[Booking], right: list[Booking], linked: Callable[[Booking, Booking], bool]
) -> frozenset[tuple[str, str]]:
    """One to one: the same payee first, then the same day, then the nearest."""
    edges = _edges(left, right, linked)
    options = sorted(
        (one.payees.isdisjoint(other.payees), days_apart(one, other), one, other)
        for one in left
        for other in edges[one.key]
    )
    nearest: dict[str, str] = {}
    taken: set[str] = set()
    for _, _, one, other in options:
        if one.key not in nearest and other.key not in taken:
            nearest[one.key] = other.key
            taken.add(other.key)
    return frozenset(nearest.items())
