"""A bank's own export and a plain file that cover the same days: both load,
and each booking counts once.

All data here is made up.
"""

from __future__ import annotations

import time
from datetime import date, timedelta
from itertools import permutations
from pathlib import Path
from typing import Any

import pytest

from apps.api.import_changes import ImportChanges
from packages.pipelines import import_changes
from tests.overlap_support import (
    JOINT,
    Overlapping,
    as_shared,
    bank,
    month_of_bank,
    month_of_plain,
    plain,
)
from tests.take_back_support import assert_same_figures

SHOP = ("2026-03-05", "-10.00", "Example Shop")
CAFE = ("2026-03-09", "-4.50", "Example Cafe")
WAGE = ("2026-03-15", "2000.00", "Example Employer")
BANK = month_of_bank((*SHOP, "R1"), (*CAFE, "R2"), (*WAGE, "R3"))
PLAIN = month_of_plain(SHOP, CAFE, WAGE)


def only(root: Path, kind: str, source: bytes) -> Overlapping:
    home = Overlapping(root)
    assert getattr(home, kind)(source).status_code == 201
    return home


@pytest.mark.parametrize("first", ["bank", "plain"])
def test_the_same_period_from_both_files_is_one_file(tmp_path: Path, first: str) -> None:
    home = Overlapping(tmp_path / "both")
    sources = {"bank": BANK, "plain": PLAIN}
    second = "plain" if first == "bank" else "bank"
    for kind in (first, second):
        assert getattr(home, kind)(sources[kind]).status_code == 201
    assert home.total() == (5, 17.5)
    # The bank's rows are the ones that count, whichever came first.
    alone = only(tmp_path / "alone", "bank", BANK)
    assert home.total() == alone.total()
    kept = "SELECT entity_key FROM fact_transaction_current ORDER BY 1"
    assert home.install.warehouse.fetchall(kept) == alone.install.warehouse.fetchall(kept)


def test_two_equal_purchases_on_one_day_stay_two(tmp_path: Path) -> None:
    twice_bank = month_of_bank((*SHOP, "R1"), (*SHOP, "R2"))
    twice_plain = month_of_plain(SHOP, SHOP)
    once_bank, once_plain = month_of_bank((*SHOP, "R1")), month_of_plain(SHOP)
    for number, (one, other) in enumerate(
        [(twice_bank, twice_plain), (twice_bank, once_plain), (once_bank, twice_plain)]
    ):
        for order in ("bank first", "plain first"):
            home = Overlapping(tmp_path / f"{number}-{order}")
            uploads = [lambda: home.bank(one), lambda: home.plain(other)]  # noqa: B023
            for upload in uploads if order == "bank first" else reversed(uploads):
                assert upload().status_code == 201
            assert home.total() == (4, 23.0), (number, order)
    alone = only(tmp_path / "alone", "plain", twice_plain)
    assert alone.total() == (4, 23.0)


def test_posted_three_days_later_and_a_real_second_purchase(tmp_path: Path) -> None:
    home = only(tmp_path / "a", "bank", month_of_bank(("2026-03-15", "-10.00", "Example Shop", "R1")))
    bought = ("2026-03-12", "-10.00", "Example Shop")
    assert home.plain(month_of_plain(bought)).status_code == 201
    assert home.total() == (3, 13.0)
    [shifted] = [p for p in home.overlap(max(home.in_force()))["pairs"] if p["why"] == "near_day"] or [
        p for run in home.in_force() for p in home.overlap(run)["pairs"] if p["why"] == "near_day"
    ][:1]
    assert {shifted["row"]["booked_at"], shifted["partner"]["booked_at"]} == {
        "2026-03-12",
        "2026-03-15",
    }

    second = only(tmp_path / "b", "bank", month_of_bank((*SHOP, "R1")))
    later = ("2026-03-08", "-10.00", "Example Shop")
    assert second.plain(month_of_plain(SHOP, later)).status_code == 201
    assert second.total() == (4, 23.0)


def test_different_references_are_two_bookings(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", month_of_bank((*SHOP, "R1")))
    assert home.bank(month_of_bank((*SHOP, "R2")), "later.csv").status_code == 201
    assert home.total() == (4, 23.0)


OTHER_NAME = month_of_plain(("2026-03-05", "-10.00", "EXAMPLE SHOP 12 HELSINKI"), CAFE)
TWO = month_of_bank((*SHOP, "R1"), (*CAFE, "R2"))


@pytest.mark.parametrize("first", ["bank", "plain"])
def test_a_payee_written_differently_is_asked_about(tmp_path: Path, first: str) -> None:
    sources = {"bank": TWO, "plain": OTHER_NAME}
    second = "plain" if first == "bank" else "bank"
    for same, expected in ((True, (4, 17.5)), (False, (5, 27.5))):
        home = Overlapping(tmp_path / str(same))
        assert getattr(home, first)(sources[first]).status_code == 201
        before = (home.published(), home.warehouse(), home.in_force())
        run_id = home.held(getattr(home, second)(sources[second]))

        shown = home.overlap(run_id)
        assert (shown["state"], shown["already"], shown["new"]) == ("waiting", 3, 0)
        [question] = shown["questions"]
        assert {question["row"]["payee"], question["candidates"][0]["payee"]} == {
            "Example Shop",
            "EXAMPLE SHOP 12 HELSINKI",
        }
        # Leaving at the question changes nothing.
        assert (home.published(), home.warehouse(), home.in_force()) == before

        done = home.answer_all(run_id, same=same)
        assert done["state"] == "counts"
        assert home.total() == expected
        assert home.overlap(run_id) == {
            **home.overlap(run_id),
            "state": "imported",
            "imported_as": done["run_id"],
        }


def test_answers_must_fit_the_questions(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", TWO)
    run_id = home.held(home.plain(OTHER_NAME))
    [question] = home.overlap(run_id)["questions"]
    row, candidate = question["row"]["key"], question["candidates"][0]["key"]
    before = home.in_force()
    for answers in ({}, {row: "made-up"}, {row: candidate, "made-up": None}):
        assert home.answer(run_id, answers).status_code == 409, answers
    assert home.in_force() == before
    # The same click twice is one import.
    for _ in range(2):
        assert home.answer(run_id, {row: candidate}, request_id="click").status_code == 200
    assert len(home.in_force()) == 2
    assert home.total() == (4, 17.5)


def test_taking_either_file_back_leaves_the_other_alone(tmp_path: Path) -> None:
    alone = {
        "bank": only(tmp_path / "bank", "bank", TWO),
        "plain": only(tmp_path / "plain", "plain", OTHER_NAME),
    }
    for first in ("bank", "plain"):
        home = Overlapping(tmp_path / f"{first}-first")
        sources = {"bank": TWO, "plain": OTHER_NAME}
        second = "plain" if first == "bank" else "bank"
        runs = {first: getattr(home, first)(sources[first]).json()["run"]["run_id"]}
        waiting = home.held(getattr(home, second)(sources[second]))
        runs[second] = home.answer_all(waiting, same=True)["run_id"]
        both = (home.published(), home.warehouse())
        assert home.total() == (4, 17.5)

        for gone, left in (("bank", "plain"), ("plain", "bank")):
            preview = home.client.get(f"/runs/{runs[gone]}/take-back").json()
            assert (preview["rows_changed"], preview["rows_unchanged"]) == (0, 4)
            assert home.take_back(runs[gone]).status_code == 200
            assert_same_figures(home, alone[left])
            # Nothing is asked again.
            assert home.bring_back(runs[gone]).status_code == 200
            assert (home.published(), home.warehouse()) == both

        for order in permutations(runs):
            for kind in order:
                assert home.take_back(runs[kind]).status_code == 200
            assert home.total() == (0, 0)
            for kind in order:
                assert home.bring_back(runs[kind]).status_code == 200
            assert (home.published(), home.warehouse()) == both


def test_three_files_in_any_order(tmp_path: Path) -> None:
    """The plain file overlaps with two exports, which overlap with each other."""
    early = bank(
        ("2026-03-01", "-1.00", "Edge", "A1"), (*SHOP, "A2"), ("2026-03-20", "-7.00", "Shop", "A3")
    )
    late = bank(("2026-03-20", "-7.00", "Shop", "A3"), ("2026-03-28", "-8.00", "Shop", "A4"))
    text = plain(
        ("2026-03-01", "-1.00", "Edge"),
        SHOP,
        ("2026-03-18", "-7.00", "Shop"),
        ("2026-03-28", "-8.00", "Shop"),
        ("2026-03-28", "-9.00", "Shop"),
    )
    seen = []
    for number, order in enumerate(permutations(range(3))):
        home = Overlapping(tmp_path / str(number))
        send = [
            lambda: home.bank(early, "early.csv"),  # noqa: B023
            lambda: home.bank(late, "late.csv"),  # noqa: B023
            lambda: home.plain(text),  # noqa: B023
        ]
        runs = []
        for index in order:
            response = send[index]()
            if response.status_code == 409:
                runs.append(home.answer_all(home.held(response), same=True)["run_id"])
            else:
                assert response.status_code == 201, response.text
                runs.append(response.json()["run"]["run_id"])
        assert home.total() == (5, 35.0), order
        kept = "SELECT booked_at, amount, entity_key FROM fact_transaction_current ORDER BY ALL"
        seen.append(home.install.warehouse.fetchall(kept))
        for run_id in runs:
            before = (home.published(), home.warehouse())
            assert home.take_back(run_id).status_code == 200
            assert home.bring_back(run_id).status_code == 200
            assert (home.published(), home.warehouse()) == before
    assert all(rows == seen[0] for rows in seen)


def test_an_answer_can_be_taken_back(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", TWO)
    run_id = home.answer_all(home.held(home.plain(OTHER_NAME)), same=True)["run_id"]
    assert home.client.get("/runs/overlaps").json() == {"files": [], "waiting": []}
    [answered] = [p for p in home.overlap(run_id)["pairs"] if p["why"] == "answered"]

    taken = home.client.post(
        f"/runs/{run_id}/overlap", json={"take_back": [answered["row"]["key"]]}
    )
    assert taken.status_code == 200, taken.text
    # Both count until somebody says so again, and the question is open.
    assert home.total() == (5, 27.5)
    assert home.client.get("/runs/overlaps").json()["files"] == [
        {"run_id": run_id, "file_name": "plain.csv", "questions": 1}
    ]
    assert home.answer_all(run_id, same=False)["run_id"] == run_id
    assert home.total() == (5, 27.5)
    assert home.client.get("/runs/overlaps").json() == {"files": [], "waiting": []}
    [apart] = home.overlap(run_id)["apart"]
    assert [other["payee"] for other in apart["others"]] == ["Example Shop"]
    home.client.post(f"/runs/{run_id}/overlap", json={"take_back": [apart["row"]["key"]]})
    home.answer_all(run_id, same=True)
    assert home.total() == (4, 17.5)


def test_a_pair_made_without_asking_can_be_undone(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", month_of_bank(("2026-03-15", "-10.00", "Example Shop", "R1")))
    bought = ("2026-03-12", "-10.00", "Example Shop")
    run_id = home.plain(month_of_plain(bought)).json()["run"]["run_id"]
    [near] = [p for p in home.overlap(run_id)["pairs"] if p["why"] == "near_day"]
    assert home.answer(run_id, {near["row"]["key"]: None}).status_code == 200
    assert home.total() == (4, 23.0)
    home.client.post(f"/runs/{run_id}/overlap", json={"take_back": [near["row"]["key"]]})
    assert home.total() == (3, 13.0)


def test_bringing_back_asks_what_was_never_asked(tmp_path: Path) -> None:
    home = Overlapping(tmp_path)
    run_id = home.plain(OTHER_NAME).json()["run"]["run_id"]
    home.take_back(run_id)
    assert home.bank(TWO).status_code == 201
    alone = home.total()
    for response in (home.bring_back(run_id), home.client.get(f"/runs/{run_id}/bring-back")):
        assert response.status_code == 400
        assert response.json()["blocked_reason"] == "needs_answers"
    assert home.total() == alone
    assert home.overlap(run_id)["state"] == "taken_back"
    assert home.answer_all(run_id, same=True) == {
        "run_id": run_id,
        "state": "counts",
        "figures_updated": True,
        "undecided": 0,
    }
    assert home.total() == (4, 17.5)


def test_an_overlap_can_be_shown_before_importing(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", BANK)
    more = month_of_plain(SHOP, CAFE, WAGE, ("2026-03-20", "-6.00", "Example Kiosk"))
    response = home.client.post(
        "/ingest/account-transactions",
        data={"show_overlap_first": "1"},
        files={"file": ("plain.csv", more, "text/csv")},
    )
    run_id = home.held(response)
    shown = home.overlap(run_id)
    assert (shown["already"], shown["new"], shown["questions"]) == (5, 1, [])
    assert home.total() == (5, 17.5)
    assert home.answer(run_id, {}).json()["state"] == "counts"
    assert home.total() == (6, 23.5)
    # A file that shares nothing is not held.
    alone = home.client.post(
        "/ingest/account-transactions",
        data={"show_overlap_first": "1"},
        files={"file": ("april.csv", plain(("2026-04-20", "-6.00", "Kiosk")), "text/csv")},
    )
    assert alone.status_code == 201, alone.text


def test_figures_of_an_earlier_release_are_worked_out_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Files loaded before this release counted two equal rows of one file once."""
    home = only(tmp_path, "plain", month_of_plain(SHOP, SHOP))
    store = home.install.warehouse
    store.execute(
        "UPDATE transaction_observation SET entity_key = r.loaded_key "
        "FROM transaction_rekeyed r WHERE r.observation_id = transaction_observation.observation_id"
    )
    store.execute("DELETE FROM transaction_rekeyed")
    store.execute(
        "DELETE FROM fact_transaction_current WHERE entity_key NOT IN "
        "(SELECT entity_key FROM transaction_observation)"
    )
    store.execute("DELETE FROM import_change_mark WHERE step = 'recounted'")
    # Stopped before the figures are published: the next start finishes it.
    with monkeypatch.context() as patched:

        def stop(*args: Any, **kwargs: Any) -> None:
            raise RuntimeError("stopped")

        patched.setattr(import_changes, "_publish", stop)
        home.restart()
    home.restart()
    assert home.total() == (4, 23.0)
    # The app says so until somebody has seen it.
    [note] = home.client.get("/runs/recounts").json()["recounts"]
    [booking] = note["bookings"]
    assert (booking["booked_at"], booking["times_before"], booking["times_after"]) == (SHOP[0], 1, 2)
    assert [file["file_name"] for file in booking["files"]] == ["plain.csv"]
    [march] = note["months"]
    assert (march["month"], march["expense_before"], march["expense_after"]) == (
        "2026-03",
        "13.00",
        "23.00",
    )
    home.restart()
    assert len(home.client.get("/runs/recounts").json()["recounts"]) == 1
    seen = f"/runs/recounts/{note['recount_id']}/seen"
    assert home.client.post(seen).status_code == 204
    assert home.client.get("/runs/recounts").json() == {"recounts": []}
    assert home.client.post("/runs/recounts/other/seen").status_code == 404
    home.restart()
    assert home.client.get("/runs/recounts").json() == {"recounts": []}
    alone = only(tmp_path / "new", "plain", month_of_plain(SHOP, SHOP))
    assert_same_figures(home, alone)


def test_only_an_operator_sees_and_answers() -> None:
    from apps.api.auth_policies import _runs_read_role, _runs_retry_role
    from packages.platform.auth.contracts import UserRole

    class Context:
        def __init__(self, path: str) -> None:
            self.path = path

    assert _runs_retry_role(Context("/runs/abc/overlap")) is UserRole.OPERATOR  # type: ignore[arg-type]
    assert _runs_read_role(Context("/runs/abc/overlap")) is None  # type: ignore[arg-type]
    assert _runs_retry_role(Context("/runs/recounts/abc/seen")) is UserRole.OPERATOR  # type: ignore[arg-type]
    assert _runs_read_role(Context("/runs/recounts")) is UserRole.READER  # type: ignore[arg-type]
    assert _runs_read_role(Context("/runs/overlaps")) is UserRole.READER  # type: ignore[arg-type]


def test_the_account_is_the_same_however_it_is_written(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", BANK)
    source = PLAIN.replace(JOINT.encode(), b" JOINT ")
    assert home.plain(source).status_code == 201
    assert home.total() == (5, 17.5)


def test_one_reference_written_in_two_ways_gives_one_sum(tmp_path: Path) -> None:
    """The page and the figures once each took another of the two spellings."""
    old = month_of_bank((*SHOP, "R1"))
    new = month_of_bank(("2026-03-05", "-10.00", "Shop Fixed", "R1"))
    for number, order in enumerate(permutations(["old", "new", "plain"])):
        home = Overlapping(tmp_path / str(number))
        for name in order:
            source = {"old": old, "new": new, "plain": month_of_plain(SHOP)}[name]
            response = home.plain(source) if name == "plain" else home.bank(source, f"{name}.csv")
            if response.status_code == 409:
                home.answer_all(home.held(response), same=True)
        assert home.total() == (3, 13.0), order
        runs = home.in_force()
        for run_id in runs:
            before = (home.published(), home.warehouse())
            home.take_back(run_id)
            home.bring_back(run_id)
            assert (home.published(), home.warehouse()) == before, order
        shown = [home.overlap(run_id) for run_id in runs]
        assert {(s["already"], s["new"], len(s["questions"])) for s in shown} == {(3, 0, 0)}, order


def test_a_weekly_purchase_at_the_end_of_a_file_is_asked_about(tmp_path: Path) -> None:
    home = only(
        tmp_path,
        "bank",
        bank(("2026-03-02", "-1.00", "A", "1"), ("2026-03-03", *SHOP[1:], "2"), ("2026-03-08", "-2.00", "B", "3")),
    )
    week = plain(("2026-03-02", "-1.00", "A"), ("2026-03-08", *SHOP[1:]), ("2026-03-08", "-2.00", "B"))
    run_id = home.held(home.plain(week))
    done = home.answer_all(run_id, same=False)
    assert (done["undecided"], home.total()) == (0, (4, 23.0))
    [apart] = home.overlap(done["run_id"])["apart"]
    # Open again, both count, and every answer of the API says so.
    taken = home.client.post(
        f"/runs/{done['run_id']}/overlap", json={"take_back": [apart["row"]["key"]]}
    ).json()
    assert (taken["undecided"], home.overlap(done["run_id"])["undecided"]) == (1, 1)
    assert home.total() == (4, 23.0)


def test_taking_back_a_file_says_what_became_uncertain(tmp_path: Path) -> None:
    """The long export showed that no other purchase was near; the short one doesn't."""
    late = ("2026-03-15", "-10.00", "Example Shop", "R1")
    home = only(tmp_path, "bank", month_of_bank(late))
    short = bank(("2026-03-14", "-3.00", "Kiosk", "R2"), late, ("2026-03-16", "-4.00", "Kiosk", "R3"))
    assert home.bank(short, "short.csv").status_code == 201
    assert home.plain(month_of_plain(("2026-03-12", "-10.00", "Example Shop"))).status_code == 201
    [long] = [r for r in home.in_force() if home.run(r)["file_name"] == "bank.csv"]
    answer = home.take_back(long).json()
    assert answer["undecided"] == 1
    assert "may count twice until you decide" in answer["message"]
    assert home.bring_back(long).json()["undecided"] == 0


def test_one_amount_written_in_two_ways_is_one_amount(tmp_path: Path) -> None:
    home = only(tmp_path / "files", "plain", month_of_plain(("2026-03-05", "-10", "Example Shop")))
    assert home.plain(month_of_plain(SHOP, CAFE), "more.csv").status_code == 201
    assert home.total() == (4, 17.5)
    rows = month_of_plain(("2026-03-05", "-10", "Example Shop"), ("2026-03-05", "-10.0", "Example Shop"))
    both = only(tmp_path / "rows", "plain", rows)
    assert both.total() == (4, 23.0)
    [run_id] = both.in_force()
    assert both.overlap(run_id)["new"] == 4


@pytest.mark.parametrize("ends_with", ["the next press", "a start", "nothing more"])
def test_an_answered_import_that_was_stopped_is_finished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ends_with: str
) -> None:
    from packages.domains.finance.pipelines import transaction_recompute

    home = only(tmp_path, "bank", TWO)
    more = month_of_plain(
        ("2026-03-05", "-10.00", "EXAMPLE SHOP 12 HELSINKI"), CAFE, ("2026-03-20", "-6.00", "Kiosk")
    )
    run_id = home.held(home.plain(more))
    answers = as_shared(home.overlap(run_id))
    with monkeypatch.context() as patched:

        def stop(*args: Any, **kwargs: Any) -> None:
            raise RuntimeError("stopped")

        patched.setattr(transaction_recompute, "_recompute_current", stop)
        if ends_with != "nothing more":
            # As when the process ends: nothing tries again on its own.
            patched.setattr(ImportChanges, "_continue_later", lambda self: None)
        first = home.answer(run_id, answers, request_id="click")
        assert (first.status_code, first.json()["figures_updated"]) == (200, False)
        assert home.total() == (4, 17.5)
    if ends_with == "the next press":
        again = home.answer(run_id, answers, request_id="click")
        assert (again.status_code, again.json()["figures_updated"]) == (200, True)
    elif ends_with == "a start":
        home.restart()
    else:
        waited = time.monotonic()
        while home.total() != (5, 23.5) and time.monotonic() - waited < 30:
            time.sleep(0.2)
    assert home.total() == (5, 23.5)


def test_another_answer_to_an_imported_file_is_refused(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", TWO)
    run_id = home.held(home.plain(OTHER_NAME))
    [question] = home.overlap(run_id)["questions"]
    row = question["row"]["key"]
    assert home.answer(run_id, {row: question["suggested"]}).status_code == 200
    refused = home.answer(run_id, {row: None})
    assert (refused.status_code, "imported already" in refused.json()["detail"]) == (409, True)
    assert home.total() == (4, 17.5)


def test_figures_whose_writing_was_stopped_are_written_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Older figures may be out by then, while the marks say that all is done."""
    home = only(tmp_path / "home", "bank", TWO)
    run_id = home.answer_all(home.held(home.plain(OTHER_NAME)), same=True)["run_id"]
    [pair] = [p for p in home.overlap(run_id)["pairs"] if p["why"] == "answered"]
    stops = iter([True])
    real_publish = import_changes._publish

    def publish_then_stop(transformation: Any, reporting: Any, runs: Any, **more: Any) -> None:
        real_publish(transformation, reporting, runs, **more)
        if next(stops, None):
            # Another process caught up meanwhile; this one ends before it looks again.
            store = home.install.warehouse
            seq = store.fetchall("SELECT max(seq) FROM import_change_mark")[0][0]
            store.execute("UPDATE import_change_mark SET seq = ? WHERE step = 'published'", [seq])
            raise RuntimeError("stopped")

    published: list[Any] = []
    with monkeypatch.context() as patched:
        patched.setattr(import_changes, "_publish", publish_then_stop)
        patched.setattr(ImportChanges, "_continue_later", lambda self: None)
        taken = home.client.post(
            f"/runs/{run_id}/overlap", json={"take_back": [pair["row"]["key"]]}
        )
        assert taken.json()["figures_updated"] is False
        patched.setattr(
            import_changes, "_publish", lambda *args, **more: published.append(more["since"])
        )
        home.client.get(f"/runs/{run_id}/take-back")  # Asks for current figures first.
    assert published == [None]


def _purchases(days: list[tuple[int, int]], amount: str) -> list[tuple[str, str, str]]:
    return [(f"2026-{month:02}-{day:02}", amount, "Example Cafe") for month, day in days]


@pytest.mark.parametrize("first", ["bank", "plain"])
def test_a_daily_coffee_at_the_end_of_a_file_is_asked_row_by_row(
    tmp_path: Path, first: str
) -> None:
    """The bank's file ends on 5 March, the plain one begins on 3 March."""
    early = [(2, day) for day in range(1, 29)] + [(3, day) for day in range(1, 6)]
    late = [(3, day) for day in range(3, 32)] + [(4, day) for day in range(1, 6)]
    seen_by_bank = _purchases(early, "-4.50")
    files = {
        "bank": bank(*((*row, f"R{number}") for number, row in enumerate(seen_by_bank))),
        "plain": plain(*_purchases(late, "-4.50")),
    }
    home = only(tmp_path, first, files[first])
    second = "plain" if first == "bank" else "bank"
    run_id = home.held(getattr(home, second)(files[second]))
    overlap = home.overlap(run_id)
    assert not [question for question in overlap["questions"] if question["suggested"]]
    done = home.answer(run_id, _truthfully(overlap, days_later=0))
    assert done.status_code == 200, done.text
    assert home.total() == (64, 288.0)
    assert home.client.get("/runs/overlaps").json() == {"files": [], "waiting": []}


def _workday(day: date) -> date:
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _truthfully(overlap: dict[str, Any], *, days_later: int) -> dict[str, str | None]:
    """The bank books a purchase so many days later, on a working day."""

    def bought(row: dict[str, Any]) -> date:
        day = date.fromisoformat(row["booked_at"])
        if row["file_name"].startswith("bank") or not days_later:
            return day
        return _workday(day + timedelta(days=days_later))

    return {
        question["row"]["key"]: next(
            (c["key"] for c in question["candidates"] if bought(c) == bought(question["row"])), None
        )
        for question in overlap["questions"]
    }


@pytest.mark.parametrize(
    "order", [("bank3", "plain3", "bank4", "plain4"), ("plain3", "bank4", "bank3", "plain4")]
)
def test_answers_stay_true_when_the_next_month_arrives(tmp_path: Path, order: tuple[str, ...]) -> None:
    """A coffee every working day, booked on the next one."""
    days = [date(2026, 2, 20) + timedelta(days=n) for n in range(80)]
    coffees = [(day, _workday(day + timedelta(days=1))) for day in days if day.weekday() < 5]
    files, inside = {}, {}
    for month, last in ((3, 31), (4, 30)):
        for side, kind in enumerate(("plain", "bank")):
            seen = [one for one in coffees if one[side].month == month]
            rows = [(one[side].isoformat(), "-4.50", "Example Cafe") for one in seen]
            own = [
                (date(2026, month, day).isoformat(), f"-{side}.{month}{day % 7}", f"Edge {kind}")
                for day in (1, last)
            ]
            name = f"{kind}{month}"
            inside[name] = {one[0] for one in seen}
            files[name] = (
                plain(own[0], *rows, own[1])
                if kind == "plain"
                else bank(
                    (*own[0], f"A{month}"),
                    *((*row, f"R{one[0]:%m%d}") for row, one in zip(rows, seen, strict=True)),
                    (*own[1], f"B{month}"),
                )
            )
    home = Overlapping(tmp_path)
    counted: set[date] = set()
    for loaded, name in enumerate(order, 1):
        kind = name[:-1]
        response = getattr(home, kind)(files[name], f"{name}.csv")
        if response.status_code == 409:
            run_id = home.held(response)
            done = home.answer(run_id, _truthfully(home.overlap(run_id), days_later=1))
            assert done.status_code == 200, done.text
        counted |= inside[name]
        assert home.client.get("/runs/overlaps").json() == {"files": [], "waiting": []}
        assert home.total()[0] == len(counted) + 2 * loaded, name


def test_a_waiting_file_is_listed_until_somebody_decides(tmp_path: Path) -> None:
    home = only(tmp_path, "bank", TWO)
    listed = lambda: home.client.get("/runs/overlaps").json()["waiting"]  # noqa: E731
    run_id = home.held(home.plain(OTHER_NAME))
    rows = home.client.get(f"/runs/{run_id}").json()["run"]["row_count"]
    assert listed() == [{"run_id": run_id, "file_name": "plain.csv", "bookings": rows}]
    # The same file again is still one file that waits.
    again = home.held(home.plain(OTHER_NAME))
    assert [file["run_id"] for file in listed()] == [again]

    before = home.total()
    left = home.client.post(f"/runs/{again}/overlap", json={"leave_out": True})
    assert (left.status_code, left.json()["state"]) == (200, "waiting"), left.text
    assert (listed(), home.total()) == ([], before)
    # Uploading it once more asks again, and leaving it out was no last word.
    home.held(home.plain(OTHER_NAME))
    assert len(listed()) == 1
    counts_as = home.answer_all(again, same=True)["run_id"]
    assert listed() == []
    refused = home.client.post(f"/runs/{again}/overlap", json={"leave_out": True})
    assert refused.status_code == 409
    # Taken back is decided too.
    home.client.post(f"/runs/{counts_as}/take-back", json={})
    assert listed() == []
