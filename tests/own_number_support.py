"""A household that pays its card bill from the current account. All data is synthetic."""

from __future__ import annotations

from typing import Any

from tests.take_back_support import Household

#: A made-up number, written as a bank prints it.
NUMBER = "FI99 1234 5600 0785 7741"
NORMAL = NUMBER.replace(" ", "")
OTHER_NUMBER = "FI88 9999 0000 1111 2222"
CARD_COMPANY = "Example Card Company"

_ACCOUNT_HEADER = (
    '"Kirjauspäivä";"Arvopäivä";"Määrä EUROA";"Laji";"Selitys";"Saaja/Maksaja";'
    '"Saajan tilinumero";"Saajan pankin BIC";"Viite";"Viesti";"Arkistointitunnus"'
)
_CARD_HEADER = (
    '"Kirjauspäivä";"Arvopäivä";"Määrä";"Kurssi";"Selite";"Maksaja";"Saaja";"Arkistointitunnus"'
)


def account_export(*rows: tuple[str, str, str, str] | tuple[str, str, str, str, str]) -> bytes:
    """Rows of (day, amount, payee or payer, archive reference[, recipient number])."""
    lines = [
        f"{r[0]};{r[0]};{r[1]};710;TILISIIRTO;{r[2]};{r[4] if len(r) > 4 else ''};;;;{r[3]}"  # type: ignore[misc]
        for r in rows
    ]
    return "\n".join([_ACCOUNT_HEADER, *lines, ""]).encode()


def card_export(*rows: tuple[str, str, str, str]) -> bytes:
    """Rows of (day, amount, shop or payer, archive reference)."""
    lines = [
        f"{d};{d};{a.replace(chr(44), chr(46))};EUR;OSTO;{p};{p};{r}" for d, a, p, r in rows
    ]
    return "\n".join([_CARD_HEADER, *lines, ""]).encode()


#: The bill is paid once across a month end and once across a year end.
CURRENT = account_export(
    ("2026-10-01", "3000,00", "Example Employer", "C1"),
    ("2026-10-31", "-150,00", CARD_COMPANY, "C2", NUMBER),
    ("2026-11-30", "-1084,50", CARD_COMPANY, "C3", NUMBER.replace(" ", "").lower()),
    ("2026-12-31", "-90,00", CARD_COMPANY, "C4", NUMBER),
    ("2026-11-10", "-60,00", "Example Grocer", "C5", OTHER_NUMBER),
)
CARD = card_export(
    ("2026-10-12", "-100,00", "Example Shop", "K1"),
    ("2026-10-20", "-70,00", "Example Grocer", "K2"),
    ("2026-10-25", "20,00", "Example Shop", "K3"),
    ("2026-11-02", "150,00", "Example Holder", "K4"),
    ("2026-11-15", "-1084,50", "Example Furniture", "K5"),
    ("2026-12-02", "1084,50", "Example Holder", "K6"),
    ("2026-12-12", "-90,00", "Example Shop", "K7"),
    ("2027-01-03", "90,00", "Example Holder", "K8"),
)


class Cards(Household):
    def overview(self) -> dict[str, Any]:
        response = self.client.get("/own-accounts")
        assert response.status_code == 200, response.text
        return response.json()

    def question(self) -> dict[str, Any]:
        [question] = self.overview()["questions"]
        return question

    def answer_question(
        self, question: dict[str, Any], own: bool = True, account: str | None = "Card", **body: Any
    ):
        return self.client.post(
            f"/own-accounts/questions/{question['run_id']}/{question['row_number']}",
            json={"own": own, "account_id": account if own else None, **body},
        )

    def answered(self, own: bool = True, account: str = "Card") -> str:
        response = self.answer_question(self.question(), own, account)
        assert response.status_code == 200, response.text
        assert response.json()["figures_updated"] is True
        return str(response.json()["answer_id"])

    def undo(self, answer_id: str, **body: Any):
        return self.client.post(f"/own-accounts/{answer_id}/take-back", json=body)

    def redo(self, answer_id: str, **body: Any):
        return self.client.post(f"/own-accounts/{answer_id}/bring-back", json=body)

    def months(self) -> dict[str, tuple[float, float]]:
        rows = self.client.get("/reports/monthly-cashflow").json()["rows"]
        return {r["booking_month"]: (float(r["income"]), float(r["expense"])) for r in rows}
