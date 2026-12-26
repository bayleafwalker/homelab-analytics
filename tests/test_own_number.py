"""A card bill paid from the current account counts once. All data is synthetic."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from packages.domains.finance.pipelines import own_numbers
from tests.own_number_support import (
    CARD,
    CARD_COMPANY,
    CURRENT,
    NUMBER,
    OTHER_NUMBER,
    Cards,
    account_export,
    card_export,
)
from tests.take_back_files_support import imported, source
from tests.take_back_support import assert_same_figures, csv

BEFORE = {
    "2026-10": (3020.0, 320.0),
    "2026-11": (150.0, 2229.0),
    "2026-12": (1084.5, 180.0),
    "2027-01": (90.0, 0.0),
}
# Money out is the purchases and the grocer's; the refund still counts.
AFTER = {
    "2026-10": (3020.0, 170.0),
    "2026-11": (0.0, 1144.5),
    "2026-12": (0.0, 90.0),
    "2027-01": (0.0, 0.0),
}


@pytest.fixture
def home(tmp_path: Path) -> Cards:
    return Cards(tmp_path / "home")


@pytest.fixture
def other(tmp_path: Path) -> Cards:
    return Cards(tmp_path / "other")


def _load(household: Cards) -> tuple[str, str]:
    return (
        household.imported(CURRENT, "current.csv", "Current"),
        household.imported(CARD, "card.csv", "Card"),
    )


def _spent(household: Cards) -> dict[str, float]:
    """Money out of each published or served view that sums it."""
    get = household.client.get
    parties = get("/reports/monthly-cashflow-by-counterparty").json()["rows"]
    category = get("/reports/spend-by-category-monthly").json()["rows"]
    return {
        "counterparties": sum(float(r["expense"]) for r in parties),
        "categories": sum(float(r["total_expense"]) for r in category),
    }


def test_a_card_bill_counts_once_after_yes_and_twice_again_after_take_back(
    home: Cards,
) -> None:
    _load(home)
    assert home.months() == BEFORE
    [question] = home.overview()["questions"]
    assert question["ends"] == "7741"
    assert question["payee"] == CARD_COMPANY
    assert question["accounts"] == [
        {
            "account_id": "Card",
            "count": 3,
            "totals": [{"currency": "EUR", "amount": "1324.50"}],
        }
    ]
    untouched = (home.published(), home.warehouse())

    answer = home.answered()

    assert home.months() == AFTER
    # 170 of card shops, the furniture, the last purchase and the grocer.
    purchases = 170 + 1084.5 + 90 + 60
    assert _spent(home) == pytest.approx(
        {"counterparties": purchases, "categories": purchases}
    )
    overview = home.overview()
    assert overview["questions"] == []
    [said] = overview["answers"]
    assert (said["left_out_count"], said["not_found"]) == (3, [])
    assert said["left_out_totals"] == [{"currency": "EUR", "amount": "1324.50"}]
    answered = (home.published(), home.warehouse())

    assert home.undo(answer).status_code == 200
    assert (home.published(), home.warehouse()) == untouched
    assert home.question()["ends"] == "7741"

    assert home.redo(answer).status_code == 200
    assert (home.published(), home.warehouse()) == answered


@pytest.mark.parametrize("gone", ["current", "card"])
def test_taking_back_either_import_rests_the_answer(
    home: Cards, other: Cards, gone: str
) -> None:
    current, card = _load(home)
    answer = home.answered()
    answered = (home.published(), home.warehouse())
    run = current if gone == "current" else card

    assert home.take_back(run).status_code == 200

    if gone == "current":
        other.imported(CARD, "card.csv", "Card")
    else:
        other.imported(CURRENT, "current.csv", "Current")
    assert_same_figures(home, other)
    assert home.months() == other.months()
    [said] = home.overview()["answers"]
    assert said["answer_id"] == answer
    assert len(said["not_found"]) == (3 if gone == "card" else 0)

    assert home.bring_back(run).status_code == 200
    assert (home.published(), home.warehouse()) == answered


# The Card bill's payments and their receipts, cut into files by date.
_FILES = {
    "current-1": ("Current", CURRENT.split(b"\n")[:4] + CURRENT.split(b"\n")[5:6]),
    "current-2": ("Current", CURRENT.split(b"\n")[:1] + CURRENT.split(b"\n")[4:5]),
    "card-1": ("Card", CARD.split(b"\n")[:5]),
    "card-2": ("Card", CARD.split(b"\n")[:1] + CARD.split(b"\n")[5:9]),
}


@pytest.mark.parametrize(
    "order",
    [
        ("card-1", "current-1", "yes", "card-2", "current-2"),
        ("current-1", "card-1", "yes", "current-2", "card-2"),
        ("card-2", "current-2", "yes", "current-1", "card-1"),
        ("current-2", "current-1", "card-2", "card-1", "yes"),
        ("card-1", "card-2", "current-1", "yes", "current-2"),
    ],
    ids=lambda order: " ".join(order),
)
def test_the_order_of_imports_and_of_the_answer_does_not_matter(
    home: Cards, order: tuple[str, ...]
) -> None:
    for step in order:
        if step == "yes":
            home.answered()
        else:
            account, lines = _FILES[step]
            home.imported(b"\n".join(lines) + b"\n", f"{step}.csv", account)
    assert home.months() == AFTER
    [said] = home.overview()["answers"]
    assert (said["left_out_count"], said["not_found"]) == (3, [])


def _one_question(home: Cards, current: bytes, card: bytes) -> None:
    home.imported(current, "current.csv", "Current")
    home.imported(card, "card.csv", "Card")
    [question] = [q for q in home.overview()["questions"] if q["ends"] == "7741"]
    assert home.answer_question(question).status_code == 200


def test_only_as_many_payments_as_receipts_are_left_out(home: Cards) -> None:
    _one_question(
        home,
        account_export(
            # Two and two.
            ("2026-03-02", "-10,00", CARD_COMPANY, "A1", NUMBER),
            ("2026-03-02", "-10,00", CARD_COMPANY, "A2", NUMBER),
            # Two, and one receipt.
            ("2026-04-02", "-20,00", CARD_COMPANY, "A3", NUMBER),
            ("2026-04-03", "-20,00", CARD_COMPANY, "A4", NUMBER),
            # Received too late, and too early.
            ("2026-05-02", "-30,00", CARD_COMPANY, "A5", NUMBER),
            ("2026-06-10", "-31,00", CARD_COMPANY, "A6", NUMBER),
            # The same amount to another number.
            ("2026-07-02", "-40,00", "Example Grocer", "A7", OTHER_NUMBER),
        ),
        card_export(
            ("2026-03-03", "10,00", "Example Holder", "B1"),
            ("2026-03-04", "10,00", "Example Holder", "B2"),
            ("2026-04-04", "20,00", "Example Holder", "B3"),
            ("2026-05-08", "30,00", "Example Holder", "B4"),
            ("2026-06-08", "31,00", "Example Holder", "B5"),
            ("2026-07-03", "40,00", "Example Holder", "B6"),
        ),
    )
    [said] = home.overview()["answers"]
    assert said["left_out_count"] == 3
    assert [(p["booked_at"], p["amount"]) for p in said["not_found"]] == [
        ("2026-04-03", "20.00"),
        ("2026-05-02", "30.00"),
        ("2026-06-10", "31.00"),
    ]
    months = home.months()
    assert months["2026-03"] == (0.0, 0.0)
    assert months["2026-04"] == (0.0, 20.0)
    assert months["2026-07"] == (40.0, 40.0)


def test_money_in_another_currency_is_not_the_payment(home: Cards) -> None:
    home.imported(
        account_export(
            ("2026-03-02", "-10,00", CARD_COMPANY, "A1", NUMBER),
            ("2026-04-02", "-10,00", CARD_COMPANY, "A2", NUMBER),
        ),
        "current.csv",
        "Current",
    )
    home.imported(card_export(("2026-03-03", "10,00", "Example Holder", "B1")), "c.csv", "Card")
    home.imported(
        csv(("2026-04-03", "Card", "Example Holder", "10.00")).replace(b",EUR,", b",SEK,")
    )
    home.answered()
    [said] = home.overview()["answers"]
    assert (said["left_out_count"], len(said["not_found"])) == (1, 1)


def test_no_answers_for_good_changes_no_figure_and_can_be_taken_back(home: Cards) -> None:
    _load(home)
    untouched = (home.published(), home.warehouse())

    answer = home.answered(own=False)

    assert (home.published(), home.warehouse()) == untouched
    assert home.overview()["questions"] == []
    home.restart()
    assert home.overview()["questions"] == []
    assert home.undo(answer).status_code == 200
    assert home.question()["ends"] == "7741"
    # Answered again: the same number, so the same answer.
    assert home.answered() == answer
    assert home.months() == AFTER


def test_two_accounts_that_fit_are_both_offered(home: Cards) -> None:
    _load(home)
    home.imported(csv(("2026-11-01", "Joint", "Example Holder", "150.00")))
    assert [(a["account_id"], a["count"]) for a in home.question()["accounts"]] == [
        ("Card", 3),
        ("Joint", 1),
    ]


def test_a_lost_original_keeps_the_payments_counted_and_fails_nothing(home: Cards) -> None:
    current, _ = _load(home)
    [original] = [
        path
        for path in (home.root / "landing").rglob("*")
        if path.is_file() and path.read_bytes() == CURRENT
    ]
    original.write_bytes(CURRENT[: len(CURRENT) // 2])
    own_numbers._read.clear()

    assert home.overview() == {"questions": [], "answers": []}
    home.restart()
    assert home.months() == BEFORE


def test_the_months_shown_before_yes_are_what_yes_does(home: Cards) -> None:
    _load(home)
    question = home.question()
    untouched = (home.published(), home.warehouse())

    preview: Any = home.client.get(
        f"/own-accounts/questions/{question['run_id']}/{question['row_number']}/preview",
        params={"account_id": "Card"},
    )

    assert preview.status_code == 200, preview.text
    assert (home.published(), home.warehouse()) == untouched
    assert {
        m["month"]: (
            (float(m["income_before"]), float(m["expense_before"])),
            (float(m["income_after"]), float(m["expense_after"])),
        )
        for m in preview.json()["months"]
    } == {month: (BEFORE[month], AFTER[month]) for month in AFTER}


#: Every published table that says what was earned or spent.
_MONEY_FLOW = (
    "mart_affordability_ratios",
    "mart_budget_envelope_drift",
    "mart_budget_progress_current",
    "mart_budget_variance",
    "mart_cost_trend_12m",
    "mart_household_cost_model",
    "mart_monthly_cashflow",
    "mart_monthly_cashflow_by_counterparty",
    "mart_open_attention_items",
    "mart_recent_significant_changes",
    "mart_spend_by_category_monthly",
    "mart_spend_by_weekday_hour",
    "mart_transaction_anomalies_current",
)


def test_every_money_in_and_out_table_reads_as_if_the_payments_were_never_there(
    home: Cards, other: Cards
) -> None:
    def without(source: bytes, *rows: int) -> bytes:
        return b"\n".join(line for n, line in enumerate(source.split(b"\n")) if n not in rows)

    # So that both households end in the same month.
    later = card_export(("2027-01-05", "-5,00", "Example Shop", "K9"))
    budgets = source("budgets", f"Cards,{CARD_COMPANY.lower()},monthly,100,EUR,2026-11,")
    for household in (home, other):
        imported(household, "budgets", budgets)
    _load(home)
    home.imported(later, "later.csv", "Card")
    home.answered()
    # The same household without the three payments and the three receipts.
    other.imported(without(CURRENT, 2, 3, 4), "current.csv", "Current")
    other.imported(without(CARD, 4, 6, 8), "card.csv", "Card")
    other.imported(later, "later.csv", "Card")

    one, two = home.published(), other.published()
    for name in _MONEY_FLOW:
        assert one.get(name) == two.get(name), name
    assert one["mart_budget_variance"]
    get = home.client.get
    for path in ("/reports/cashflow-map?month=2026-11", "/reports/household-overview"):
        response = get(path)
        assert response.status_code == 200, (path, response.text)
