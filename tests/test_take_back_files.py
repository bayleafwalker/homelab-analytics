"""Taking back a loan, budget, subscription or price file. All data is synthetic."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.take_back_files_support import KINDS, imported, source, upload
from tests.take_back_support import Household, assert_same_figures, csv


@pytest.fixture()
def home(tmp_path: Path) -> Household:
    return Household(tmp_path / "home")


def _spending(home: Household) -> None:
    home.imported(csv(("2026-01-05", "Joint", "Grocer", "-40.00"), ("2026-02-05", "Joint", "Grocer", "-9")))


@pytest.mark.parametrize("shared", ["equal", "different"])
@pytest.mark.parametrize("out", [0, 1])
@pytest.mark.parametrize("kind", KINDS)
def test_taking_either_file_back_equals_having_only_the_other(
    tmp_path: Path, kind: str, out: int, shared: str
) -> None:
    second = 1 if shared == "different" else 0
    files = [source(kind, 1, 2, 3), source(kind, (3, second), 4, 5)]
    home, other = Household(tmp_path / "home"), Household(tmp_path / "other")
    for household in (home, other):
        _spending(household)
    runs = [imported(home, kind, content) for content in files]
    both = (home.published(), home.warehouse())

    assert home.take_back(runs[out]).status_code == 200
    imported(other, kind, files[1 - out])
    assert_same_figures(home, other)

    assert home.bring_back(runs[out]).status_code == 200
    assert (home.published(), home.warehouse()) == both


@pytest.mark.parametrize("kind", KINDS)
def test_a_taken_back_file_can_be_loaded_again(home: Household, kind: str) -> None:
    content = source(kind, 1, 2)
    run = imported(home, kind, content)
    before = home.warehouse()
    refused = upload(home, kind, content)
    assert refused.status_code == 409
    assert "take it back" in refused.text

    assert home.take_back(run, request_id="click").status_code == 200
    assert home.take_back(run, request_id="click").status_code == 200
    assert [change["action"] for change in home.run(run)["changes"]] == ["imported", "taken_back"]
    newest = home.client.get("/runs/changes").json()["entries"][0]
    assert (newest["run_id"], newest["action"], newest["actor"]) == (run, "taken_back", "not signed in")

    imported(home, kind, content)
    assert home.warehouse() == before


@pytest.mark.parametrize("kind", KINDS)
def test_the_result_says_what_the_file_did(home: Household, kind: str) -> None:
    imported(home, kind, source(kind, 1, 2, 3, 4, 5, 6), "first.csv")
    content = source(kind, 1, (2, 1), (3, 1), (4, 1), (5, 1), (6, 1), 7)
    response = upload(home, kind, content, "second.csv")
    outcome = response.json()["promotion"]["file_outcome"]
    assert (outcome["new"], outcome["same"], outcome["changed"]) == (1, 1, 5)
    said = " ".join(outcome["messages"])
    assert "1 row is new, 1 row was already here, 5 rows change a value." in said
    assert "5 rows replace values from first.csv: " in said
    assert "; and 2 more." in said
    assert home.run(response.json()["run"]["run_id"])["file_outcome"] == outcome


def test_the_change_is_named_with_both_values(home: Household) -> None:
    imported(home, "budgets", source("budgets", "Groceries,Groceries,monthly,400,EUR,2026-12,"), "budget-2026.csv")
    response = upload(home, "budgets", source("budgets", "Groceries,Groceries,monthly,450,EUR,2026-12,"))
    assert (
        "1 row replaces values from budget-2026.csv: Groceries 2026-12, 400.00 -> 450.00."
        in response.json()["promotion"]["file_outcome"]["messages"]
    )


@pytest.mark.parametrize("kind", KINDS)
def test_a_row_twice_in_one_file_counts_once_or_refuses_it(home: Household, kind: str) -> None:
    refused = upload(home, kind, source(kind, 1, 2, (1, 5)))
    assert refused.status_code == 400, refused.text
    [issue] = refused.json()["run"]["issues"]
    assert "rows 2 and 4" in issue["message"]
    dry = home.client.post(
        "/ingest/dry-run",
        data={"upload_path": f"/upload/{'loan-repayments' if kind == 'loans' else kind.replace('_', '-')}"},
        files={"file": ("x.csv", source(kind, 1, (1, 5)), "text/csv")},
    ).json()["preview"]
    assert dry["ready"] is False and "rows 2 and 3" in dry["issues"][0]["message"]

    response = upload(home, kind, source(kind, 1, 1, 2), "again.csv")
    assert response.status_code == 201, response.text
    assert response.json()["promotion"]["facts_loaded"] == 2
    assert (
        "1 row is in the file twice and counted once."
        in response.json()["promotion"]["file_outcome"]["messages"]
    )


@pytest.mark.parametrize("kind", KINDS)
def test_the_preview_is_exact_and_changes_nothing(home: Household, kind: str) -> None:
    imported(home, kind, source(kind, 1, 2))
    run = imported(home, kind, source(kind, (2, 1), 3, 4))
    imported(home, kind, source(kind, 4, 5))
    before = (home.published(), home.warehouse())
    preview = home.client.get(f"/runs/{run}/take-back")
    assert preview.status_code == 200, preview.text
    body = preview.json()
    # Its rows only: 3 goes, 2 falls back, 4 is in another file too.
    assert (body["rows_changed"], body["rows_replaced"], body["rows_unchanged"]) == (1, 1, 1)
    assert body["headline"], body
    assert (home.published(), home.warehouse()) == before
    notice = home.client.post(
        "/ingest/dry-run",
        data={"upload_path": f"/upload/{'loan-repayments' if kind == 'loans' else kind.replace('_', '-')}"},
        files={"file": ("x.csv", source(kind, 9), "text/csv")},
    ).json()["preview"]["take_back_notice"]
    assert notice is None


def test_subscriptions_and_prices_of_one_contract_are_rebuilt_together(tmp_path: Path) -> None:
    subscription = source("subscriptions", "Net,Fibre,monthly,30.00,EUR,2026-01-01,")
    price = source(
        "contract_prices",
        "Net,Fibre,subscription,base,monthly,35.00,USD,,2026-02-01,",
    )
    home = Household(tmp_path / "home")
    first = imported(home, "subscriptions", subscription)
    second = imported(home, "contract_prices", price)
    for out, rest, kind, content in (
        (second, first, "subscriptions", subscription),
        (first, second, "contract_prices", price),
    ):
        assert home.take_back(out).status_code == 200
        other = Household(tmp_path / kind)
        imported(other, kind, content)
        assert home.warehouse()["dim_contract"] == other.warehouse()["dim_contract"]
        assert home.bring_back(out).status_code == 200




def test_the_preview_of_a_price_file_names_the_price_that_changes(home: Household) -> None:
    imported(home, "contract_prices", source("contract_prices", 1))
    later = imported(home, "contract_prices", source("contract_prices", (1, 3)))
    preview = home.client.get(f"/runs/{later}/take-back").json()
    assert [(line["before"], line["after"]) for line in preview["headline"]] == [
        ("9.5 EUR", "6.5 EUR")
    ]
    assert "Contract 1, energy" in preview["headline"][0]["label"]
