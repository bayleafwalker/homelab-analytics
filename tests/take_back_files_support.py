"""Loan, budget, subscription and price files for the take-back tests.

All data here is synthetic.
"""

from __future__ import annotations

from typing import Any

from tests.take_back_support import Household

KINDS = ("subscriptions", "contract_prices", "budgets", "loans")
PATHS = {
    "subscriptions": "/upload/subscriptions",
    "contract_prices": "/upload/contract-prices",
    "budgets": "/upload/budgets",
    "loans": "/upload/loan-repayments",
}
HEADERS = {
    "subscriptions": "service_name,provider,billing_cycle,amount,currency,start_date,end_date",
    "contract_prices": (
        "contract_name,provider,contract_type,price_component,billing_cycle,"
        "unit_price,currency,quantity_unit,valid_from,valid_to"
    ),
    "budgets": (
        "budget_name,category,period_type,target_amount,currency,effective_from,effective_to"
    ),
    "loans": (
        "loan_id,loan_name,lender,loan_type,principal,annual_rate,term_months,start_date,"
        "payment_frequency,repayment_date,payment_amount,principal_portion,interest_portion,"
        "extra_amount,currency"
    ),
}


def row(kind: str, number: int, value: int = 0) -> str:
    """Row ``number`` of the household; ``value`` makes it say something else."""
    month = 1 + number % 12
    if kind == "subscriptions":
        return f"Service {number},Provider,monthly,{10 + number + value}.00,EUR,2026-{month:02d}-01,"
    if kind == "contract_prices":
        return (
            f"Contract {number},Provider,electricity,energy,monthly,"
            f"{5 + number + value}.50,EUR,kWh,2026-{month:02d}-01,"
        )
    if kind == "budgets":
        return f"Food {number},food{number},monthly,{100 + number + value},EUR,2026-{month:02d},"
    loan = number % 2
    return (
        f"loan-{loan},Loan {loan},Bank,personal,{10000 * (1 + loan)},0.0{3 + loan},48,2025-01-01,"
        f"monthly,2026-{month:02d}-0{1 + loan},{200 + value + number},150,50,,EUR"
    )


def source(kind: str, *rows: int | tuple[int, int] | str) -> bytes:
    lines = [
        entry if isinstance(entry, str) else row(kind, *((entry,) if isinstance(entry, int) else entry))
        for entry in rows
    ]
    return ("\n".join([HEADERS[kind], *lines]) + "\n").encode()


def upload(home: Household, kind: str, content: bytes, name: str = "") -> Any:
    return home.client.post(
        "/ingest/configured-csv",
        data={"upload_path": PATHS[kind], "source_name": "test"},
        files={"file": (name or f"{kind}.csv", content, "text/csv")},
    )


def imported(home: Household, kind: str, content: bytes, name: str = "") -> str:
    response = upload(home, kind, content, name)
    assert response.status_code == 201, response.text
    assert response.json()["promotion"]["skipped"] is False, response.text
    return str(response.json()["run"]["run_id"])
