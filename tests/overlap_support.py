"""A household with a bank's own export and a plain file of the same account.

All data here is made up.
"""

from __future__ import annotations

from typing import Any

from tests.own_number_support import account_export
from tests.take_back_support import Household, csv

JOINT = "Joint"

Row = tuple[str, str, str]


def bank(*rows: tuple[str, str, str, str]) -> bytes:
    """Rows of (day, amount, payee, reference)."""
    return account_export(*((d, a.replace(".", ","), p, r) for d, a, p, r in rows))


def plain(*rows: Row, account: str = JOINT) -> bytes:
    """Rows of (day, amount, payee)."""
    return csv(*((day, account, payee, amount) for day, amount, payee in rows))


#: Bookings on the first and last day, so that both files cover all of March.
EDGES: list[Row] = [("2026-03-01", "-1.00", "Edge"), ("2026-03-31", "-2.00", "Edge")]


def month_of_bank(*rows: tuple[str, str, str, str]) -> bytes:
    edges = [(day, amount, payee, f"EDGE{n}") for n, (day, amount, payee) in enumerate(EDGES)]
    return bank(edges[0], *rows, edges[1])


def month_of_plain(*rows: Row) -> bytes:
    return plain(EDGES[0], *rows, EDGES[1])


class Overlapping(Household):
    def bank(self, source: bytes, name: str = "bank.csv"):
        return self.upload(source, name, JOINT)

    def plain(self, source: bytes, name: str = "plain.csv"):
        return self.upload(source, name)

    def held(self, response: Any) -> str:
        """The upload waits for answers; returns its run."""
        assert response.status_code == 409, response.text
        run = response.json()["run"]
        assert run["blocked_reason"] == "needs_answers", response.text
        return str(run["run_id"])

    def overlap(self, run_id: str) -> dict[str, Any]:
        response = self.client.get(f"/runs/{run_id}/overlap")
        assert response.status_code == 200, response.text
        return response.json()

    def answer(self, run_id: str, answers: dict[str, str | None], **body: Any):
        return self.client.post(
            f"/runs/{run_id}/overlap",
            json={"answers": [{"row": r, "same_as": s} for r, s in answers.items()], **body},
        )

    def answer_all(self, run_id: str, *, same: bool, **body: Any) -> dict[str, Any]:
        """Take every suggestion, or call every row another booking."""
        questions = self.overlap(run_id)["questions"]
        response = self.answer(
            run_id,
            {q["row"]["key"]: q["suggested"] if same else None for q in questions},
            **body,
        )
        assert response.status_code == 200, response.text
        return response.json()

    def total(self) -> tuple[int, float]:
        """How many bookings count, and what was spent."""
        rows = self.client.get("/reports/monthly-cashflow").json()["rows"]
        return (
            sum(row["transaction_count"] for row in rows),
            round(sum(float(row["expense"]) for row in rows), 2),
        )

    def in_force(self) -> set[str]:
        runs = self.client.get("/runs").json()["runs"]
        return {run["run_id"] for run in runs if run["passed"] and not run["taken_back"]}
