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
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

#: Covers a purchase on a Thursday that is posted after a long weekend.
WINDOW_DAYS = 5
_WINDOW_DAYS = [timedelta(days=n) for n in range(-WINDOW_DAYS, WINDOW_DAYS + 1)]

SAME_REFERENCE = "same_reference"
SAME_DAY = "same_day"
NEAR_DAY = "near_day"
ANSWERED = "answered"


def plain_text(value: str) -> str:
    """Case and spacing say nothing about who or what is meant."""
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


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

    def covers(self, account: str, day: date) -> bool:
        return any(p.account == account and p.first <= day <= p.last for p in self.periods)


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
    #: One to one, as many as possible, nearest first. Only ever proposed.
    suggested: frozenset[tuple[str, str]]


@dataclass(frozen=True)
class Pairing:
    pairs: tuple[Pair, ...]
    doubts: tuple[Doubt, ...]


def side_of(files: Iterable[Iterable[Booking]]) -> Side:
    bookings: dict[str, Booking] = {}
    periods = set()
    for rows in files:
        days: dict[str, list[date]] = defaultdict(list)
        for row in rows:
            bookings.setdefault(row.key, row)
            days[row.account].append(row.booked_at)
        periods |= {Period(account, min(found), max(found)) for account, found in days.items()}
    return Side(bookings, frozenset(periods))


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
    here = {row.key for row in (*left, *right)}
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
        return not one.own_reference and one.payee == other.payee and possible(one, other)

    for ones, others in _clusters(left, right, same_payee):
        sure = _sure_pairs(ones, others, same_payee, plain, export)
        if sure is not None:
            pairs += sure
            taken |= {key for pair in sure for key in (pair.plain, pair.export)}
    left = [row for row in left if row.key not in taken]
    right = [row for row in right if row.key not in taken]

    doubts = []
    for ones, others in _clusters(left, right, possible):
        edges = _edges(ones, others, possible)
        options = frozenset((one, other.key) for one, found in edges.items() for other in found)
        doubts.append(Doubt(options, _suggested(ones, others, possible)))
    return Pairing(tuple(pairs), tuple(doubts))


def _edges(
    left: list[Booking], right: list[Booking], linked: Callable[[Booking, Booking], bool]
) -> Edges:
    """What each may be the same as: at most some days away, and linked."""
    by_day: dict[date, list[Booking]] = defaultdict(list)
    for other in right:
        by_day[other.booked_at].append(other)
    return {
        one.key: [
            other
            for day in _WINDOW_DAYS
            for other in by_day.get(one.booked_at + day, ())
            if linked(one, other)
        ]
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
) -> list[Pair] | None:
    """The pairs of one payee's equal amounts, or None if they are not certain."""
    pairs = []
    rest_left = []
    taken: set[str] = set()
    edges = _edges(left, right, linked)
    for one in left:
        match = next(
            (o for o in edges[one.key] if o.booked_at == one.booked_at and o.key not in taken),
            None,
        )
        if match is None:
            rest_left.append(one)
        else:
            taken.add(match.key)
            pairs.append(Pair(one.key, match.key, SAME_DAY))
    rest_right = [other for other in right if other.key not in taken]
    for ones, others in _clusters(rest_left, rest_right, linked):
        if len(ones) != 1 or len(others) != 1:
            return None
        [one], [other] = ones, others
        # Outside what the other file shows, a second purchase looks the same as
        # a booking that was posted later: one ticket in January, one in February.
        if not (
            export.covers(one.account, one.booked_at)
            and plain.covers(other.account, other.booked_at)
        ):
            return None
        pairs.append(Pair(one.key, other.key, NEAR_DAY))
    # If more could be paired by undoing a pair of one day, the days are shifted.
    return pairs if len(pairs) == len(_as_many_as_possible(left, edges)) else None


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


def _suggested(
    left: list[Booking], right: list[Booking], linked: Callable[[Booking, Booking], bool]
) -> frozenset[tuple[str, str]]:
    edges = _edges(left, right, linked)
    options = sorted(
        (one.payee != other.payee, abs(one.booked_at - other.booked_at), one, other)
        for one in left
        for other in edges[one.key]
    )
    nearest: dict[str, str] = {}
    taken: set[str] = set()
    for _, _, one, other in options:
        if one.key not in nearest and other.key not in taken:
            nearest[one.key] = other.key
            taken.add(other.key)
    most = _as_many_as_possible(left, edges)
    if len(most) > len(nearest):
        return frozenset((one, other) for other, one in most.items())
    return frozenset(nearest.items())
