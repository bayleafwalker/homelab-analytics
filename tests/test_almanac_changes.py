"""What History and the take-back pages are told. All data is synthetic."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.take_back_support import Household, csv

_CURRENT = csv(("2026-11-03", "Current", "Example Grocer", "-40.00"),
               ("2026-12-02", "Current", "Example Grocer", "-25.50"))
_JOINT = csv(("2026-12-01", "Joint", "Example Grocer", "-10.00"),
             ("2026-12-01", "Joint", "Example Payer", "4.00"))


@pytest.fixture
def home(tmp_path: Path) -> Household:
    household = Household(tmp_path)
    household.imported(_CURRENT, "current.csv")
    return household


def test_a_preview_names_the_account_that_leaves_and_its_days(home: Household) -> None:
    run_id = home.imported(_JOINT, "joint.csv")
    preview = home.client.get(f"/runs/{run_id}/take-back").json()
    assert (preview["accounts_gone"], preview["accounts_added"]) == (["Joint"], [])
    assert preview["days"] == [
        {"date": "2026-12-01", "currency": "EUR", "in_before": "4.0000", "in_after": "0",
         "out_before": "10.0000", "out_after": "0"}
    ]
    [month] = preview["months"]
    assert (month["known_before"], month["known_after"]) == (True, True)
    # Neither file shows the whole month; the one that leaves is named by itself.
    assert (month["missing_before"], month["missing_after"]) == (["Current", "Joint"], ["Current"])
    # Nothing was changed by looking.
    assert home.client.get(f"/runs/{run_id}/take-back").json() == preview

    assert home.take_back(run_id).status_code == 200
    back = home.client.get(f"/runs/{run_id}/bring-back").json()
    assert (back["accounts_gone"], back["accounts_added"]) == ([], ["Joint"])


def test_a_month_left_with_nothing_is_not_known(home: Household) -> None:
    home.imported(_JOINT, "joint.csv")
    [current] = [
        entry for entry in home.client.get("/runs/changes").json()["entries"]
        if entry["file_name"] == "current.csv"
    ]
    months = home.client.get(f"/runs/{current['run_id']}/take-back").json()["months"]
    november, december = months
    assert (november["month"], november["known_after"]) == ("2026-11", False)
    assert december["known_after"] is True
    # With Current gone, December is Joint's alone.
    assert december["missing_after"] == ["Joint"]


def test_history_names_the_accounts_of_each_file_and_the_clock(home: Household) -> None:
    run_id = home.imported(_JOINT, "joint.csv")
    assert home.take_back(run_id).status_code == 200
    body = home.client.get("/runs/changes").json()
    assert body["timezone"] == "UTC"
    assert {(entry["file_name"], tuple(entry["accounts"])) for entry in body["entries"]} == {
        ("current.csv", ("Current",)),
        ("joint.csv", ("Joint",)),
    }
