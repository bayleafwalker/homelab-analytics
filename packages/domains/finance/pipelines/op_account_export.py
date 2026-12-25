"""OP's account and credit card exports, converted to the canonical account CSV.

Neither names its account, so it is asked for. ``Arkistointitunnus`` is the
bank's booking reference and is kept as the provider reference.

The account export names the currency in the amount header and writes amounts
with a decimal comma. The card export has no currency; its amounts use a decimal
point, and ``Kurssi`` holds the row's currency code. Only euro rows are read: a
row in anything else is refused, not converted. Both
write purchases and other money out as negative amounts.
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from io import StringIO
from pathlib import Path

from packages.pipelines.csv_validation import DatasetContract, validate_csv_text

BOOKED = "kirjauspäivä"
AMOUNT = "määrä euroa"
PARTY = "saaja/maksaja"
REFERENCE = "arkistointitunnus"
TYPE = "selitys"
MESSAGE = "viesti"
_REQUIRED = {BOOKED, AMOUNT, PARTY, REFERENCE}
#: Only the account export has it; the card export names no number.
RECIPIENT_NUMBER = "saajan tilinumero"
CARD_AMOUNT = "määrä"
CARD_CURRENCY = "kurssi"
CARD_PAYER = "maksaja"
CARD_PAYEE = "saaja"
CARD_TEXT = "selite"
_CARD_REQUIRED = {
    BOOKED,
    CARD_AMOUNT,
    CARD_CURRENCY,
    CARD_TEXT,
    CARD_PAYER,
    CARD_PAYEE,
    REFERENCE,
}
_CARD_AMOUNT_PATTERN = re.compile(r"[+-]?\d+(\.\d{1,2})?")
_CANONICAL = (
    "booked_at",
    "account_id",
    "counterparty_name",
    "amount",
    "currency",
    "description",
    "provider_transaction_ref",
)
#: A decimal comma and at most two decimals; anything else is not guessed at.
_AMOUNT_PATTERN = re.compile(r"[+-]?\d+(,\d{1,2})?")
ACCOUNT_REQUIRED_MESSAGE = (
    "This OP export does not say which account it is from. Enter an account name."
)


@dataclass(frozen=True)
class ConvertedExport:
    canonical_bytes: bytes
    row_count: int
    date_from: str | None
    date_to: str | None
    #: (issue code, row number) for values that could not be read.
    issues: tuple[tuple[str, int], ...]


def _decode(source_bytes: bytes) -> str:
    try:
        return source_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return source_bytes.decode("cp1252", errors="replace")


def _rows(source_bytes: bytes) -> tuple[list[str], list[list[str]], int | None]:
    """Header, data rows and, for a broken file, the line where reading stopped."""
    reader = csv.reader(
        StringIO(_decode(source_bytes), newline=""), delimiter=";", strict=True
    )
    header: list[str] = []
    rows: list[list[str]] = []
    try:
        header = [cell.strip().lower() for cell in next(reader, [])]
        for row in reader:
            if any(cell.strip() for cell in row):
                rows.append(row)
    except csv.Error:
        return header, rows, reader.line_num
    return header, rows, None


def is_op_export(source_bytes: bytes) -> bool:
    first_line = source_bytes[:4096].split(b"\n", 1)[0]
    header, _, _ = _rows(first_line)
    return _REQUIRED <= set(header) or _CARD_REQUIRED <= set(header)


def recipient_numbers(source_bytes: bytes) -> list[str]:
    """The recipient's account number of each data row, in order; often empty."""
    header, rows, _ = _rows(source_bytes)
    column = header.index(RECIPIENT_NUMBER) if RECIPIENT_NUMBER in header else len(header)
    return [row[column].strip() if column < len(row) else "" for row in rows]


def _date(value: str) -> str | None:
    for pattern in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def _amount(value: str, pattern: re.Pattern[str] = _AMOUNT_PATTERN) -> str | None:
    text = value.replace("\u2212", "-").replace("\u00a0", "").replace(" ", "")
    if not pattern.fullmatch(text):
        return None
    return text.replace(",", ".").lstrip("+")


def convert_op_export(source_bytes: bytes, *, account_id: str) -> ConvertedExport:
    header, rows, broken_at = _rows(source_bytes)
    card = _CARD_REQUIRED <= set(header)
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(_CANONICAL)
    issues: list[tuple[str, int]] = []
    dates: list[str] = []
    references: set[str] = set()
    if broken_at is not None:
        issues.append(("unreadable_file", broken_at))
    elif not rows:
        issues.append(("no_rows", 1))
    for number, cells in enumerate(rows, start=2):
        if len(cells) != len(header):
            issues.append(("column_count_mismatch", number))
        # A stray quote can swallow whole rows into one well-formed cell.
        if any("\n" in cell or "\r" in cell for cell in cells):
            issues.append(("line_break_in_value", number))
        row = dict(zip(header, (cell.strip() for cell in cells)))
        booked = _date(row.get(BOOKED, ""))
        if card:
            amount = _amount(row.get(CARD_AMOUNT, ""), _CARD_AMOUNT_PATTERN)
            if row.get(CARD_CURRENCY, "").upper() != "EUR":
                issues.append(("not_in_euros", number))
        else:
            amount = _amount(row.get(AMOUNT, ""))
        reference = row.get(REFERENCE, "")
        if booked is None:
            issues.append(("invalid_date", number))
        else:
            dates.append(booked)
        if amount is None:
            issues.append(("invalid_decimal", number))
        if not reference:
            issues.append(("missing_reference", number))
        elif reference in references:
            issues.append(("duplicate_reference", number))
        references.add(reference)
        if card:
            # Money out names the payee, money in the payer.
            kind = row.get(CARD_TEXT, "")
            party = row.get(CARD_PAYEE if (amount or "").startswith("-") else CARD_PAYER)
            message = ""
        else:
            kind = row.get(TYPE, "")
            party = row.get(PARTY)
            message = row.get(MESSAGE, "")
        # An empty value fails landing validation, so a bad row is never dropped.
        writer.writerow(
            (
                booked or "",
                account_id,
                party or kind or "Unknown",
                amount or "",
                "EUR",
                message or kind,
                reference,
            )
        )
    return ConvertedExport(
        canonical_bytes=output.getvalue().encode("utf-8"),
        row_count=len(rows),
        date_from=min(dates, default=None),
        date_to=max(dates, default=None),
        issues=tuple(issues),
    )


def main(argv: list[str], contract: DatasetContract | None = None) -> int:
    """Dry-run one local file: counts and issue codes only, never a value."""
    if len(argv) != 1:
        print("usage: python -m packages.domains.finance.pipelines.op_account_export FILE")
        return 2
    source_bytes = Path(argv[0]).read_bytes()
    recognised = is_op_export(source_bytes)
    print(f"recognised_as_op_export={'yes' if recognised else 'no'}")
    if not recognised:
        return 1
    if contract is None:
        from packages.domains.finance.pipelines.account_transaction_service import (
            ACCOUNT_TRANSACTION_CONTRACT,
        )

        contract = ACCOUNT_TRANSACTION_CONTRACT
    converted = convert_op_export(source_bytes, account_id="dry-run")
    result = validate_csv_text(
        converted.canonical_bytes.decode("utf-8"), contract
    )
    rows = list(csv.DictReader(StringIO(converted.canonical_bytes.decode("utf-8"))))
    references = [row["provider_transaction_ref"] for row in rows]
    print(f"rows={converted.row_count}")
    print(f"distinct_references={len(set(filter(None, references)))}")
    codes = Counter(code for code, _ in converted.issues)
    print(f"conversion_issues={dict(codes)}")
    if codes["not_in_euros"]:
        # A currency code identifies nobody, and it says what was refused.
        header, data, _ = _rows(source_bytes)
        column = header.index(CARD_CURRENCY)
        found = sorted({row[column].strip() for row in data if len(row) > column})
        print(f"distinct_currencies={found[:5]}")
    print(f"validation_issues={dict(Counter(issue.code for issue in result.issues))}")
    would_import = result.passed and not converted.issues
    print(f"would_import={'yes' if would_import else 'no'}")
    return 0 if would_import else 1


__all__ = [
    "ACCOUNT_REQUIRED_MESSAGE",
    "ConvertedExport",
    "convert_op_export",
    "is_op_export",
]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
