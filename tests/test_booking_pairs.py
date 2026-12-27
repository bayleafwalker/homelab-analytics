"""When a booking of a bank export and one of a plain file are the same one.

All data here is made up.
"""

from __future__ import annotations

import random
import time
from datetime import date, timedelta
from decimal import Decimal

from packages.domains.finance.pipelines.booking_pairs import (
    Booking,
    Pairing,
    pair_bookings,
    side_of,
)

FIRST = date(2026, 3, 1)


def row(key: str, day: int, amount: str = "-10", payee: str = "shop", **more) -> Booking:
    return Booking(
        booked_at=FIRST + timedelta(days=day - 1),
        key=key,
        account=more.pop("account", "joint"),
        currency=more.pop("currency", "EUR"),
        amount=Decimal(amount),
        payee=payee,
        **more,
    )


#: Bookings that make each file cover the whole month and match nothing.
def month(rows: list[Booking], kind: str) -> list[Booking]:
    return [
        row(f"{kind}-first", 1, "-900" if kind == "p" else "-901", "edge"),
        *rows,
        row(f"{kind}-last", 31, "-902" if kind == "p" else "-903", "edge"),
    ]


def pairing(
    plain: list[Booking], export: list[Booking], answers=None, whole_month: bool = True
) -> Pairing:
    if whole_month:
        plain, export = month(plain, "p"), month(export, "e")
    return pair_bookings(side_of([plain]), side_of([export]), answers or {})


def paired(result: Pairing) -> set[tuple[str, str]]:
    return {(pair.plain, pair.export) for pair in result.pairs}


def options(result: Pairing) -> set[tuple[str, str]]:
    return {option for doubt in result.doubts for option in doubt.options}


def test_the_same_day_and_payee_are_one_booking() -> None:
    result = pairing([row("p", 5)], [row("e", 5)])
    assert (paired(result), result.doubts) == ({("p", "e")}, ())


def test_two_equal_purchases_on_a_day_need_two_partners() -> None:
    two = pairing([row("p1", 5), row("p2", 5)], [row("e1", 5), row("e2", 5)])
    assert (len(two.pairs), two.doubts) == (2, ())
    for plain, export in (
        ([row("p1", 5), row("p2", 5)], [row("e1", 5)]),
        ([row("p1", 5)], [row("e1", 5), row("e2", 5)]),
    ):
        one_is_new = pairing(plain, export)
        assert (len(one_is_new.pairs), one_is_new.doubts) == (1, ())


def test_posted_three_days_later_is_the_same_booking() -> None:
    result = pairing([row("p", 12)], [row("e", 15)])
    assert (paired(result), result.doubts) == ({("p", "e")}, ())
    assert result.pairs[0].why == "near_day"


def test_near_the_end_of_a_file_another_day_is_asked_about() -> None:
    """A weekly purchase: the bank's second and the plain file's first are outside."""
    result = pairing(
        [row("p0", 2, "-1"), row("p", 8), row("p9", 8, "-3")],
        [row("e0", 2, "-4"), row("e", 3), row("e9", 8, "-5")],
        whole_month=False,
    )
    assert (paired(result), options(result)) == (set(), {("p", "e")})
    # Five days on either side of the two must be in both files.
    for days, sure in (((6, 9), True), ((5, 9), False), ((23, 26), True), ((23, 27), False)):
        result = pairing([row("p", days[0])], [row("e", days[1])])
        assert (paired(result) == {("p", "e")}) is sure, days
        assert (options(result) == {("p", "e")}) is not sure, days


def test_a_regular_purchase_is_only_sure_where_no_partner_can_be_hidden() -> None:
    """Bought on 6, 8 and 10 and posted two days later: 8 and 10 match by chance."""
    week = [row("p0", 7, "-1"), row("p1", 8), row("p2", 10), row("p9", 13, "-3")]
    posted = [row("e0", 7, "-4"), row("e1", 8), row("e2", 10), row("e9", 13, "-5")]
    result = pairing(week, posted, whole_month=False)
    assert paired(result) == set()
    assert len(options(result)) == 4
    # Once only, it is taken for the same.
    once = pairing(week[:2] + week[3:], posted[:2] + posted[3:], whole_month=False)
    assert (paired(once), once.doubts) == ({("p1", "e1")}, ())


def test_a_booking_that_the_bank_wrote_in_two_ways_matches_either() -> None:
    first, second = row("e", 12, payee="shop"), row("e", 20, payee="the shop")
    for files in ([[first], [second]], [[second], [first]]):
        files = [month(rows, "e") for rows in files]
        for one in (row("p", 12, payee="shop"), row("p", 20, payee="the shop")):
            result = pair_bookings(side_of([month([one], "p")]), side_of(files), {})
            assert (paired(result), result.doubts) == ({("p", "e")}, ())


def test_a_second_purchase_three_days_later_stays() -> None:
    result = pairing([row("p1", 5), row("p2", 8)], [row("e", 5)])
    assert (paired(result), result.doubts) == ({("p1", "e")}, ())
    result = pairing([row("p", 5)], [row("e1", 5), row("e2", 8)])
    assert (paired(result), result.doubts) == ({("p", "e1")}, ())


def test_a_second_purchase_after_the_other_file_ends_is_asked_about() -> None:
    """A ticket on the last day of March and one on the first of April."""
    result = pairing(
        [row("p0", 32, "-4"), row("p", 32), row("p9", 60, "-5")],
        [row("e0", 1, "-6"), row("e", 31)],
        whole_month=False,
    )
    assert (paired(result), options(result)) == (set(), {("p", "e")})


def test_shifted_purchases_are_asked_about_and_not_lost() -> None:
    """The second was posted on day 11; day 8 is the first one, posted late."""
    result = pairing([row("p1", 5), row("p2", 8)], [row("e1", 8), row("e2", 11)])
    assert paired(result) == set()
    [doubt] = result.doubts
    assert doubt.options == {("p1", "e1"), ("p2", "e1"), ("p2", "e2")}
    assert doubt.suggested == {("p1", "e1"), ("p2", "e2")}


def test_several_possible_partners_are_asked_about() -> None:
    result = pairing([row("p", 5)], [row("e1", 4), row("e2", 6)])
    assert (paired(result), options(result)) == (set(), {("p", "e1"), ("p", "e2")})


def test_a_sure_pair_is_settled_before_a_weak_one() -> None:
    # In file order p1 would take e1, which p2 matches on the day.
    result = pairing([row("p1", 5), row("p2", 7)], [row("e1", 7)])
    assert (paired(result), result.doubts) == ({("p2", "e1")}, ())


def test_another_payee_is_asked_about() -> None:
    result = pairing([row("p", 5, payee="shop oy")], [row("e", 5)])
    assert (paired(result), options(result)) == (set(), {("p", "e")})
    # Not when each has a partner of its own name.
    both = [row("p1", 5), row("p2", 6, payee="cafe")], [row("e1", 5), row("e2", 6, payee="cafe")]
    result = pairing(*both)
    assert (paired(result), result.doubts) == ({("p1", "e1"), ("p2", "e2")}, ())


def test_a_reference_of_the_files_own_is_never_paired_silently() -> None:
    result = pairing([row("p", 5, own_reference=True)], [row("e", 5)])
    assert (paired(result), options(result)) == (set(), {("p", "e")})


def test_a_shared_reference_is_the_same_booking() -> None:
    result = pairing([row("k", 5, own_reference=True)], [row("k", 9, payee="other")])
    assert (paired(result), result.doubts) == ({("k", "k")}, ())


def test_nothing_else_is_compared() -> None:
    for other in (
        row("e", 5, "-10.01"),
        row("e", 5, "10"),
        row("e", 5, currency="SEK"),
        row("e", 5, account="savings"),
        row("e", 11),
    ):
        result = pairing([row("p", 5)], [other])
        assert (paired(result), result.doubts) == (set(), ())
    assert paired(pairing([row("p", 5, "-10.0")], [row("e", 5, "-10.00")])) == {("p", "e")}


def test_answers_decide() -> None:
    plain, export = [row("p", 5, payee="shop oy")], [row("e", 5)]
    same = pairing(plain, export, {("p", "e"): True})
    assert (paired(same), same.doubts) == ({("p", "e")}, ())
    different = pairing(plain, export, {("p", "e"): False})
    assert (paired(different), different.doubts) == (set(), ())
    # Also against a pair that was made without asking.
    apart = pairing([row("p", 12)], [row("e", 15)], {("p", "e"): False})
    assert (paired(apart), apart.doubts) == (set(), ())
    # About a booking that no file has any more.
    assert paired(pairing(plain, [], {("p", "e"): True})) == set()


def test_a_booking_said_to_be_two_others_is_one_of_them() -> None:
    plain = [row("p1", 5, payee="a"), row("p2", 5, payee="b")]
    result = pairing(plain, [row("e", 5)], {("p1", "e"): True, ("p2", "e"): True})
    assert len(result.pairs) == 1


def _random_files(seed: int) -> tuple[list[Booking], list[Booking]]:
    chance = random.Random(seed)

    def rows(kind: str) -> list[Booking]:
        return [
            row(
                f"{kind}{number}",
                chance.randint(1, 14),
                payee=chance.choice(["shop", "shop", "cafe"]),
                amount=chance.choice(["-10", "-10", "-20"]),
                own_reference=kind == "p" and chance.random() < 0.1,
            )
            for number in range(chance.randint(0, 7))
        ]

    return rows("p"), rows("e")


def test_every_file_is_settled_by_one_round_of_answers() -> None:
    asked = 0
    for seed in range(1500):
        plain, export = _random_files(seed)
        chance = random.Random(seed)
        whole = chance.random() < 0.5
        result = pairing(plain, export, whole_month=whole)
        used = [key for pair in result.pairs for key in (pair.plain, pair.export)]
        assert len(used) == len(set(used)), seed
        answers: dict[tuple[str, str], bool] = {}
        taken: set[str] = set()
        # As the page asks: per row of the new file, which one it is, or none.
        side = chance.choice([0, 1])
        for doubt in result.doubts:
            asked += 1
            assert not {key for option in doubt.options for key in option} & set(used), seed
            for new in sorted({option[side] for option in doubt.options}):
                mine = sorted(o for o in doubt.options if o[side] == new)
                free = [o for o in mine if o[1 - side] not in taken]
                chosen = chance.choice([None, *free])
                if chosen:
                    answers[chosen] = True
                    taken.add(chosen[1 - side])
                else:
                    answers.update({option: False for option in mine})
        settled = pairing(plain, export, answers, whole_month=whole)
        assert settled.doubts == (), seed
        said = {pair for pair, same in answers.items() if same}
        assert paired(settled) == paired(result) | said, seed
    assert asked > 500


def test_the_order_of_rows_and_files_changes_nothing() -> None:
    for seed in range(300):
        plain, export = _random_files(seed)
        result = pairing(plain, export)
        mixed = random.Random(seed)
        again_plain, again_export = plain[:], export[:]
        mixed.shuffle(again_plain)
        mixed.shuffle(again_export)
        assert pairing(again_plain, again_export) == result or (
            paired(pairing(again_plain, again_export)) == paired(result)
            and options(pairing(again_plain, again_export)) == options(result)
        )
        # Seen from the other side it is the same question.
        turned = pairing(
            [row_ for row_ in export], [row_ for row_ in plain if not row_.own_reference]
        )
        if not any(r.own_reference for r in plain):
            assert {(b, a) for a, b in options(turned)} == options(result)
            assert len(turned.pairs) == len(result.pairs)


def test_years_of_a_daily_ticket_are_quick() -> None:
    days = range(1, 2500)
    plain = [row(f"p{day:05}", day) for day in days]
    export = [row(f"e{day:05}", day + 2) for day in days]
    started = time.monotonic()
    result = pairing(plain, export, whole_month=False)
    assert time.monotonic() - started < 5
    [doubt] = result.doubts
    assert len(doubt.suggested) == len(plain)
    # On the same days too: posted a day later, the first and last would be alone.
    same = pairing(plain, [row(f"e{day:05}", day) for day in days], whole_month=False)
    [doubt] = same.doubts
    assert {(one[1:], other[1:]) for one, other in doubt.suggested} == {
        (f"{day:05}", f"{day:05}") for day in days
    }
