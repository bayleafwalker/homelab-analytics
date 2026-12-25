"""A loan file without the loan's details is refused, and old installs recover."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.domains.finance.pipelines.loan_models import (
    DIM_LOAN,
    FACT_LOAN_REPAYMENT_SET_ASIDE_TABLE,
    FACT_LOAN_REPAYMENT_TABLE,
    loan_repayment_id,
)
from packages.pipelines.transformation_service import TransformationService
from tests.test_builtin_upload_api import FIXTURES, Api, api  # noqa: F401

COMPLETE = (FIXTURES / "loan_repayments_valid.csv").read_bytes()
FOUR_COLUMNS = (
    b"loan_id,repayment_date,payment_amount,currency\nmortgage-001,2026-01-01,1700.00,EUR\n"
)
_DETAILS = ("loan_name", "lender", "principal", "annual_rate", "term_months", "start_date")


def _without(column: str) -> bytes:
    rows = [line.split(",") for line in COMPLETE.decode().strip().splitlines()]
    index = rows[0].index(column)
    return "\n".join(",".join(r[:index] + r[index + 1 :]) for r in rows).encode()


def _store_as_v0_2_3_did(api: Api) -> None:  # noqa: F811
    """What the four-column file left behind before the reports failed."""
    blank = {column.name: None for column in DIM_LOAN.attribute_columns}
    api.store.upsert_dimension_rows(
        DIM_LOAN,
        [{**blank, "loan_id": "mortgage-001", "currency": "EUR"}],
        source_run_id="bad-run",
    )
    api.store.insert_rows(
        FACT_LOAN_REPAYMENT_TABLE,
        [
            {
                "repayment_id": loan_repayment_id("mortgage-001", "2026-01-01"),
                "loan_id": "mortgage-001",
                "repayment_date": "2026-01-01",
                "repayment_month": "2026-01",
                "payment_amount": "1700.00",
                "currency": "EUR",
                "run_id": "bad-run",
            }
        ],
    )


def _overview(api: Api) -> dict[str, Decimal]:  # noqa: F811
    return dict(
        api.store.fetchall("SELECT loan_id, original_principal FROM mart_loan_overview")
    )


@pytest.mark.parametrize("column", _DETAILS)
def test_a_file_missing_one_detail_names_it_and_stores_nothing(api: Api, column: str) -> None:  # noqa: F811
    response = api.upload("loan-repayments", _without(column))

    assert response.status_code == 400, response.text
    issues = response.json()["run"]["issues"]
    assert [issue["column"] for issue in issues] == [column]
    assert api.store.fetchall("SELECT COUNT(*) FROM fact_loan_repayment") == [(0,)]
    assert api.store.fetchall("SELECT COUNT(*) FROM dim_loan") == [(0,)]


def test_a_file_with_only_the_repayments_is_refused_before_storing(api: Api) -> None:  # noqa: F811
    response = api.upload("loan-repayments", FOUR_COLUMNS)

    assert response.status_code == 400, response.text
    assert "principal" in response.json()["run"]["issues"][0]["message"]
    assert api.store.fetchall("SELECT COUNT(*) FROM fact_loan_repayment") == [(0,)]
    assert api.upload("loan-repayments", COMPLETE).status_code == 201


def test_an_install_with_a_stored_incomplete_loan_takes_a_complete_file(api: Api) -> None:  # noqa: F811
    _store_as_v0_2_3_did(api)
    stored = api.store.fetchall_dicts("SELECT * FROM fact_loan_repayment")
    # Restart on the upgraded release over the same warehouse.
    TransformationService(api.store)

    response = api.upload("loan-repayments", COMPLETE)

    assert response.status_code == 201, response.text
    assert _overview(api) == {
        "mortgage-001": Decimal("350000"),
        "personal-001": Decimal("12000"),
    }
    # Nothing is lost: the bad rows are closed or set aside as they were.
    assert api.store.fetchall(
        "SELECT is_current FROM dim_loan WHERE source_run_id = 'bad-run'"
    ) == [(False,)]
    set_aside = api.store.fetchall_dicts(f"SELECT * FROM {FACT_LOAN_REPAYMENT_SET_ASIDE_TABLE}")
    assert set_aside == stored
    # The move can be taken back from what was kept.
    key = [stored[0]["repayment_id"]]
    api.store.execute("DELETE FROM fact_loan_repayment WHERE repayment_id = ?", key)
    api.store.execute(
        f"INSERT INTO fact_loan_repayment SELECT * FROM {FACT_LOAN_REPAYMENT_SET_ASIDE_TABLE} "
        "WHERE repayment_id = ?",
        key,
    )
    assert api.store.fetchall_dicts(
        "SELECT * FROM fact_loan_repayment WHERE repayment_id = ?", key
    ) == stored


def test_an_incomplete_version_does_not_hide_the_complete_one(api: Api) -> None:  # noqa: F811
    assert api.upload("loan-repayments", COMPLETE).status_code == 201
    blank = {column.name: None for column in DIM_LOAN.attribute_columns}
    api.store.upsert_dimension_rows(
        DIM_LOAN, [{**blank, "loan_id": "mortgage-001", "currency": "EUR"}]
    )
    TransformationService(api.store).refresh_publications(["mart_loan_overview"])

    assert _overview(api)["mortgage-001"] == Decimal("350000")


def test_an_incomplete_loan_alone_does_not_block_the_reports(api: Api) -> None:  # noqa: F811
    _store_as_v0_2_3_did(api)

    service = TransformationService(api.store)
    service.refresh_publications(["mart_loan_overview", "mart_debt_overview"])

    assert _overview(api) == {}
    assert service.get_current_dimension_rows("dim_loan") == []


def test_a_second_incomplete_file_does_not_leave_the_install_stuck(api: Api) -> None:  # noqa: F811
    header, first = COMPLETE.decode().strip().splitlines()[:2]
    assert api.upload("loan-repayments", f"{header}\n{first}".encode()).status_code == 201
    blank = {column.name: None for column in DIM_LOAN.attribute_columns}
    for month, run in (("02", "bad-feb"), ("03", "bad-mar")):
        api.store.upsert_dimension_rows(
            DIM_LOAN,
            [{**blank, "loan_id": "mortgage-001", "currency": "EUR"}],
            source_run_id=run,
        )
        api.store.insert_rows(
            FACT_LOAN_REPAYMENT_TABLE,
            [
                {
                    "repayment_id": loan_repayment_id("mortgage-001", f"2026-{month}-01"),
                    "loan_id": "mortgage-001",
                    "repayment_date": f"2026-{month}-01",
                    "repayment_month": f"2026-{month}",
                    "payment_amount": "1700.00",
                    "currency": "EUR",
                    "run_id": run,
                }
            ],
        )
    stored = api.store.fetchall_dicts(
        "SELECT * FROM fact_loan_repayment WHERE run_id LIKE 'bad-%' ORDER BY run_id"
    )
    names = header.split(",")
    rows = []
    for month in ("02", "03"):
        row = first.split(",")
        row[names.index("repayment_date")] = f"2026-{month}-01"
        rows.append(",".join(row))

    response = api.upload("loan-repayments", "\n".join([header, *rows]).encode())

    assert response.status_code == 201, response.text
    assert api.store.fetchall_dicts(
        f"SELECT * FROM {FACT_LOAN_REPAYMENT_SET_ASIDE_TABLE} ORDER BY run_id"
    ) == sorted(stored, key=lambda row: row["run_id"])
