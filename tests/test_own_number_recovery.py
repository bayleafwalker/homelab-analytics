"""An answer that was stopped half-way, and any order of changes.

All data here is synthetic.
"""

from __future__ import annotations

import random
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

import apps.api.import_changes as api_changes
import packages.pipelines.import_changes as settling
from packages.domains.finance.pipelines import own_number_links, own_numbers
from packages.pipelines.runs_in_force import OWN_ACCOUNT
from packages.storage.change_record import ChangeRequest
from packages.storage.run_metadata import RunMetadataRepository
from tests.own_number_support import (
    CARD,
    CARD_COMPANY,
    CURRENT,
    NORMAL,
    NUMBER,
    OTHER_NUMBER,
    Cards,
    account_export,
    card_export,
)
from tests.take_back_support import assert_same_figures
from tests.test_attention_record_api import DuckPublicationStore
from tests.test_saved_uploads import _fail_once


def _load(household: Cards) -> list[str]:
    return [
        household.imported(CURRENT, "current.csv", "Current"),
        household.imported(CARD, "card.csv", "Card"),
    ]


_STOPS: dict[str, tuple[Any, str]] = {
    "after the record": (own_numbers, "_write_payments"),
    "after the rows are written": (settling, "recompute_transactions"),
    "before the mark": (settling, "write_import_mark"),
    "before publishing": (settling, "publish_account_figures"),
    "while publishing": (DuckPublicationStore, "replace_rows"),
}


@pytest.mark.parametrize(
    ("stop", "undo"),
    [*((stop, False) for stop in _STOPS), ("before publishing", True)],
)
def test_a_stop_anywhere_is_finished_after_a_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop: str, undo: bool
) -> None:
    home, other = Cards(tmp_path / "home"), Cards(tmp_path / "other")
    _load(home)
    _load(other)
    answer = home.answered() if undo else ""
    question = None if undo else home.question()
    if not undo:
        other.answered()
    # No background thread: the process is gone.
    monkeypatch.setattr("apps.api.import_changes.ImportChanges._continue_later", lambda self: None)
    target, name = _STOPS[stop]
    if stop == "while publishing":
        original, calls = DuckPublicationStore.replace_rows, []

        def third_fails(*args: Any, **kwargs: Any) -> Any:
            calls.append(1)
            if len(calls) == 3:
                raise RuntimeError("killed")
            return original(*args, **kwargs)

        monkeypatch.setattr(target, name, third_fails)
    else:
        _fail_once(monkeypatch, target, name, RuntimeError("killed"))

    response = home.undo(answer) if question is None else home.answer_question(question)

    assert response.status_code == 200, response.text
    assert response.json()["figures_updated"] is False
    home.restart()
    assert_same_figures(home, other)


def test_an_answer_given_while_the_figures_are_settled_is_not_counted_as_done(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home, other = Cards(tmp_path / "home"), Cards(tmp_path / "other")
    runs = _load(home)
    _load(other)
    other.answered()
    read = api_changes.read_own_number_payments

    def answered_just_after(service: Any, transformation_service: Any) -> None:
        read(service, transformation_service)
        monkeypatch.setattr(api_changes, "read_own_number_payments", read)
        _record(tmp_path / "home", True)

    monkeypatch.setattr(api_changes, "read_own_number_payments", answered_just_after)
    home.restart()  # Nothing to settle yet, so the start does not read.
    preview = home.client.get(f"/runs/{runs[0]}/take-back")
    assert preview.status_code == 200, preview.text
    home.restart()

    assert_same_figures(home, other)


def _record(root: Path, own: bool) -> None:
    """An answer written without the steps that follow it."""
    RunMetadataRepository(root / "runs.db").record_change(
        ChangeRequest(
            target_kind=OWN_ACCOUNT,
            target_id="said",
            value={"number": NORMAL, "account_id": "Card" if own else None, "own": own},
            actor="test",
            request_id="said",
        )
    )


def _as_an_earlier_release(household: Cards, monkeypatch: pytest.MonkeyPatch, act: Any) -> None:
    """``act`` as the release before the answers: no pairs, the marks move on."""
    with monkeypatch.context() as earlier:
        earlier.setattr(own_number_links, "number_pairs", lambda store: set())
        earlier.setattr(own_numbers, "_write_payments", lambda *args: None)
        earlier.setattr(api_changes, "reopen_stale_figures", lambda *args: None)
        # It also writes its own view at every start.
        household.install.warehouse.execute(
            f"CREATE OR REPLACE VIEW {own_number_links.TRANSFER_LINK_VIEW} AS "
            "SELECT 'bank_reference' AS link_kind, NULL::VARCHAR AS income_entity_key, "
            "NULL::VARCHAR AS expense_entity_key WHERE FALSE"
        )
        act(household)


def _take_back_and_load_again(household: Cards) -> None:
    [run] = [
        run["run_id"]
        for run in household.client.get("/runs").json()["runs"]
        if run["file_name"] == "current.csv"
    ]
    assert household.take_back(run).status_code == 200
    household.imported(CURRENT, "current.csv", "Current")


@pytest.mark.parametrize("stop", [None, "after the rows are written", "while publishing"])
def test_figures_an_earlier_release_computed_are_computed_again_at_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stop: str | None
) -> None:
    home, other = Cards(tmp_path / "home"), Cards(tmp_path / "other")
    for household in (home, other):
        _load(household)
        household.answered()
    _as_an_earlier_release(home, monkeypatch, _take_back_and_load_again)
    _take_back_and_load_again(other)
    assert home.months() != other.months()

    if stop:
        monkeypatch.setattr(
            "apps.api.import_changes.ImportChanges._continue_later", lambda self: None
        )
        target, name = _STOPS[stop]
        _fail_once(monkeypatch, target, name, RuntimeError("killed"))
        home.restart()
    home.restart()

    assert_same_figures(home, other)


def _save_a_category(household: Cards) -> None:
    response = household.client.put(
        f"/categories/overrides/{CARD_COMPANY}", params={"category": "bills"}
    )
    assert response.status_code < 300, response.text


def test_reports_an_earlier_release_wrote_after_saving_a_category_are_written_again(
    tmp_path: Path,
) -> None:
    """That writes the reports by category, and leaves the list of transfers as it was."""
    home, other = Cards(tmp_path / "home"), Cards(tmp_path / "other")
    _load(home)
    home.answered()
    with pytest.MonkeyPatch.context() as earlier:
        _as_an_earlier_release(home, earlier, _save_a_category)
    _load(other)
    _save_a_category(other)
    other.answered()
    assert home.published() != other.published()

    home.restart()

    assert_same_figures(home, other)


def test_a_payment_file_that_is_readable_again_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home, other = Cards(tmp_path / "home"), Cards(tmp_path / "other")
    runs = {}
    for household in (home, other):
        for name in ("current-1", "current-2", "card-1", "card-2"):
            account, content = _FILES[name]
            runs[household, name] = household.imported(content, f"{name}.csv", account)
    other.answered()
    read = own_numbers.recipient_payments

    def missing(service: Any, run: Any) -> Any:
        if run.run_id == runs[home, "current-2"]:
            raise OSError("not there")
        return read(service, run)

    with monkeypatch.context() as broken:
        broken.setattr(own_numbers, "recipient_payments", missing)
        home.answered()
        assert home.months() != other.months()

    home.restart()

    assert_same_figures(home, other)
    assert home.overview()["answers"][0]["not_found"] == []


def test_nothing_is_settled_again_when_the_figures_are_right(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = Cards(tmp_path)
    _load(home)
    home.answered()
    monkeypatch.setattr(settling, "recompute_transactions", lambda *args: pytest.fail("again"))
    monkeypatch.setattr(settling, "publish_account_figures", lambda *a, **k: pytest.fail("again"))

    home.restart()


_TWO_CARDS = {
    "Current": account_export(
        ("2026-10-01", "3000,00", "Example Employer", "T1"),
        ("2026-10-15", "-150,00", CARD_COMPANY, "T2", NUMBER),
        ("2026-10-15", "-150,00", CARD_COMPANY, "T3", OTHER_NUMBER),
    ),
    "Card": card_export(
        ("2026-10-10", "-100,00", "Example Shop", "T4"),
        ("2026-10-16", "150,00", "Example Holder", "T5"),
    ),
    "Visa": card_export(
        ("2026-10-11", "-40,00", "Example Grocer", "T6"),
        ("2026-10-16", "150,00", "Example Holder", "T7"),
    ),
}


def test_two_numbers_and_two_cards_with_equal_amounts_in_a_seeded_order(
    tmp_path: Path,
) -> None:
    chosen = random.Random(7)
    home = Cards(tmp_path / "home")
    own = {NUMBER[-4:]: "Card", OTHER_NUMBER[-4:]: "Visa"}
    waiting = list(_TWO_CARDS)
    runs: list[str] = []
    answers: list[str] = []
    while waiting or len(answers) < 2:
        questions = home.overview()["questions"]
        offered = [
            question
            for question in questions
            if own[question["ends"]] in {a["account_id"] for a in question["accounts"]}
        ]
        if offered and (not waiting or chosen.random() < 0.5):
            question = chosen.choice(offered)
            response = home.answer_question(question, account=own[question["ends"]])
            assert response.status_code == 200, response.text
            answers.append(response.json()["answer_id"])
        else:
            name = waiting.pop(chosen.randrange(len(waiting)))
            runs.append(home.imported(_TWO_CARDS[name], f"{name}.csv", name))
    for step, back in ((home.undo, home.redo), (home.take_back, home.bring_back)):
        picked = chosen.choice(answers if step == home.undo else runs)
        assert step(picked).status_code == 200
        assert back(picked).status_code == 200
    home.restart()

    assert home.months() == {"2026-10": (3000.0, 140.0)}
    assert [answer["left_out_count"] for answer in home.overview()["answers"]] == [1, 1]


_LINES = {"Current": CURRENT.split(b"\n"), "Card": CARD.split(b"\n")}


def _file(account: str, *rows: int) -> tuple[str, bytes]:
    lines = _LINES[account]
    return account, b"\n".join([lines[0], *(lines[row] for row in rows)]) + b"\n"


# The bill's payments and receipts, cut into files by date.
_FILES = {
    "current-1": _file("Current", 1, 2, 3, 5),
    "current-2": _file("Current", 4),
    "card-1": _file("Card", 1, 2, 3, 4),
    "card-2": _file("Card", 5, 6, 7, 8),
}
Snapshot = tuple[dict[str, Counter], dict[str, Counter]]


def _direct(root: Path, files: frozenset[str], answer: bool | None) -> Snapshot:
    """An install that only ever had these files and, maybe, this answer."""
    household = Cards(root)
    if answer is not None:
        _record(root, answer)  # Before any file: there is nothing to ask about yet.
    for name in sorted(files):
        account, content = _FILES[name]
        household.imported(content, f"{name}.csv", account)
    household.restart()
    return household.published(), household.warehouse()


def _same(left: Cards, right: Snapshot, steps: list[str]) -> None:
    for kind, one, two in zip(
        ("published", "warehouse"), (left.published(), left.warehouse()), right, strict=True
    ):
        for name in sorted(one.keys() | two.keys()):
            assert one.get(name, Counter()) == two.get(name, Counter()), (kind, name, steps)


_direct_installs: dict[tuple[frozenset[str], bool | None], Snapshot] = {}


@pytest.mark.parametrize(
    "seed",
    [pytest.param(seed, marks=[pytest.mark.slow] if seed >= 2 else []) for seed in range(100)],
)
def test_random_sequences_equal_an_install_built_in_the_end_state(
    tmp_path: Path, seed: int
) -> None:
    chosen = random.Random(seed)
    home = Cards(tmp_path / "home")
    runs: dict[str, str] = {}
    out: set[str] = set()
    answer_id = ""
    said: bool | None = None
    answer_out = False
    steps: list[str] = []
    for _ in range(chosen.randint(5, 10)):
        choices = [*_FILES, *_FILES]
        questions = home.overview()["questions"] if said is None else []
        if questions:
            choices += ["yes", "yes", "yes", "no"]
        if answer_id:
            choices += ["answer", "answer", "answer"]
        step = chosen.choice(choices)
        if step in _FILES:
            if step not in runs:
                account, content = _FILES[step]
                runs[step] = home.imported(content, f"{step}.csv", account)
                steps.append(f"import {step}")
            elif step in out:
                assert home.bring_back(runs[step]).status_code == 200, steps
                out.discard(step)
                steps.append(f"bring back {step}")
            else:
                assert home.take_back(runs[step]).status_code == 200, steps
                out.add(step)
                steps.append(f"take back {step}")
        elif step == "answer":
            response = home.redo(answer_id) if answer_out else home.undo(answer_id)
            assert response.status_code == 200, (response.text, steps)
            steps.append("bring back answer" if answer_out else "take back answer")
            answer_out = not answer_out
            said_now = home.overview()["answers"][0]["own"]
            said = None if answer_out else said_now
        else:
            response = home.answer_question(questions[0], own=step == "yes")
            assert response.status_code == 200, (response.text, steps)
            answer_id = response.json()["answer_id"]
            said, answer_out = step == "yes", False
            steps.append(step)
    state = (frozenset(runs) - out, said)
    if state not in _direct_installs:
        _direct_installs[state] = _direct(tmp_path / "direct", *state)
    _same(home, _direct_installs[state], steps)
