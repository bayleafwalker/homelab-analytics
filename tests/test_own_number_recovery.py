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
from packages.domains.finance.pipelines import own_numbers
from packages.pipelines.runs_in_force import OWN_ACCOUNT
from packages.storage.change_record import ChangeRequest
from packages.storage.run_metadata import RunMetadataRepository
from tests.own_number_support import CARD, CURRENT, NORMAL, Cards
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
