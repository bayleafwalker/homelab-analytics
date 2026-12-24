"""An OP export and a plain CSV never both count one account on the same dates.

Nothing can tell whether their rows are the same bookings. The kind is that of
the uploaded file, not of its columns: a plain CSV may carry references of its
own. An OP export covers its first to its last booking date, per account.
"""

from __future__ import annotations

import json
import logging
import unicodedata
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from packages.domains.finance.pipelines.account_transactions import (
    CanonicalTransaction,
    load_canonical_transactions_bytes,
)
from packages.domains.finance.pipelines.op_account_export import is_op_export

if TYPE_CHECKING:  # The landing service imports this module.
    from packages.storage.blob import BlobStore
    from packages.storage.run_metadata import IngestionRunRecord, RunMetadataStore

#: A run with these columns books account transactions, whatever its dataset.
_ACCOUNT_COLUMNS = frozenset(
    {"booked_at", "account_id", "counterparty_name", "amount", "currency"}
)
#: Derived from the runs, so that each is read once; safe to delete.
_INDEX_PATH = "account_transactions/booked-rows.json"
#: The warehouse stores amounts as DECIMAL(18,4).
_AMOUNT_LIMIT = Decimal(10) ** 14
_UNREADABLE = (ValueError, ArithmeticError, KeyError, TypeError, AttributeError)

logger = logging.getLogger(__name__)


def books_accounts(header: list[str] | tuple[str, ...]) -> bool:
    return _ACCOUNT_COLUMNS <= set(header)


def unbookable_reason(booking_bytes: bytes) -> str | None:
    """Why the bytes booking would read cannot be booked, or None if they can."""
    try:
        rows = load_canonical_transactions_bytes(booking_bytes)
        if all(row.amount.is_finite() and abs(row.amount) < _AMOUNT_LIMIT for row in rows):
            return None
    except _UNREADABLE:
        pass
    return (
        "Nothing was imported: this file cannot be read as account transactions. "
        "Save it as a CSV with ISO dates and ordinary amounts and upload that."
    )


def booked_rows(
    metadata_repository: RunMetadataStore, blob_store: BlobStore
) -> list[tuple[bool, list[CanonicalTransaction]]]:
    """(is an OP export, bookings) for every readable passed account run.

    A run that cannot be read is left out with a warning, so that it never stops
    another upload; it is read again next time.
    """
    # Here, because the landing service imports this module.
    from packages.pipelines.runs_in_force import runs_in_force

    runs = [
        run
        for run in runs_in_force(metadata_repository)
        if books_accounts(run.header)
    ]
    index_locator = blob_store.locate(_INDEX_PATH)
    try:
        index = json.loads(blob_store.read_bytes(index_locator))
    except Exception:  # Missing or damaged: every store raises its own type.
        index = {}
    if not isinstance(index, dict):
        index = {}
    changed = False
    result = []
    for run in runs:
        entry = _load_entry(index.get(run.run_id), run.row_count)
        if entry is None:
            try:
                entry = _read_run(run, blob_store)
            except Exception:  # As above, and whatever a damaged file raises.
                logger.warning(
                    "stored run cannot be read; left out of the overlap check",
                    extra={"run_id": run.run_id},
                    exc_info=True,
                )
                continue
            index[run.run_id] = {"op": entry[0], "rows": [_serialize(r) for r in entry[1]]}
            changed = True
        result.append(entry)
    if changed:
        blob_store.write_bytes(_INDEX_PATH, json.dumps(index).encode("utf-8"))
    return result


def overlap_refusal(
    source: bytes,
    canonical: bytes,
    header: list[str],
    metadata_repository: RunMetadataStore,
    blob_store: BlobStore,
) -> str | None:
    """Why these bookings would be counted twice, or None if they would not.

    ``source`` is the uploaded file, which says whether it is an OP export.
    """
    if not books_accounts(header):
        return None
    try:
        incoming = load_canonical_transactions_bytes(canonical)
    except _UNREADABLE:
        return None  # It cannot be booked either.
    export = is_op_export(source)
    stored = booked_rows(metadata_repository, blob_store)
    if (export, incoming) in stored:
        return None  # A repeat books nothing new; duplicate handling takes it.
    other = [rows for stored_export, rows in stored if stored_export != export]
    if export:
        return _export_over_plain(incoming, other)
    return _plain_over_export(incoming, other)


def _account_key(account_id: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", account_id).split()).casefold()


def _plain_over_export(
    incoming: list[CanonicalTransaction], stored: list[list[CanonicalTransaction]]
) -> str | None:
    covered: dict[str, list[tuple]] = {}
    for rows in stored:
        dates: dict[str, list] = {}
        for row in rows:
            dates.setdefault(_account_key(row.account_id), []).append(row.booked_at)
        for key, days in dates.items():
            covered.setdefault(key, []).append((min(days), max(days)))
    hits = [
        (row.account_id, period)
        for row in incoming
        for period in covered.get(_account_key(row.account_id), ())
        if period[0] <= row.booked_at <= period[1]
    ]
    if not hits:
        return None
    account = hits[0][0]
    periods = sorted(
        {period for name, period in hits if _account_key(name) == _account_key(account)}
    )
    listed = ", ".join(f"{first} to {last}" for first, last in periods)
    return (
        f"Nothing was imported: account '{account}' already has an OP export covering "
        f"{listed}, and this file has bookings in that period which could be counted "
        "twice. Remove the rows from that period and upload again."
    )


def _export_over_plain(
    incoming: list[CanonicalTransaction], stored: list[list[CanonicalTransaction]]
) -> str | None:
    dates: dict[str, list] = {}
    names: dict[str, str] = {}
    for row in incoming:
        key = _account_key(row.account_id)
        dates.setdefault(key, []).append(row.booked_at)
        names[key] = row.account_id
    for key, days in dates.items():
        first, last = min(days), max(days)
        unreferenced = {
            (row.booked_at, row.counterparty_name, row.amount)
            for rows in stored
            for row in rows
            if _account_key(row.account_id) == key
            and first <= row.booked_at <= last
        }
        if unreferenced:
            return (
                f"Nothing was imported: account '{names[key]}' already has "
                f"{len(unreferenced)} bookings without a bank reference between "
                f"{first} and {last}, and importing this file could count them twice. "
                f"Export a period that starts after "
                f"{max(row[0] for row in unreferenced)} and upload that."
            )
    return None


def _read_run(
    run: IngestionRunRecord, blob_store: BlobStore
) -> tuple[bool, list[CanonicalTransaction]]:
    manifest = json.loads(blob_store.read_bytes(run.manifest_path).decode("utf-8"))
    canonical_path = manifest.get("canonical_path")
    rows = load_canonical_transactions_bytes(
        blob_store.read_bytes(canonical_path or run.raw_path)
    )
    try:
        export = is_op_export(blob_store.read_bytes(run.raw_path))
    except Exception:
        if not canonical_path:
            raise
        # The original is gone: only an export has a reference on every row.
        export = all(row.provider_transaction_ref for row in rows)
    return export, rows


def _load_entry(
    entry: object, row_count: int
) -> tuple[bool, list[CanonicalTransaction]] | None:
    """An index entry, or None unless it is whole and well formed."""
    if not isinstance(entry, dict) or not isinstance(entry.get("op"), bool):
        return None
    stored = entry.get("rows")
    if not isinstance(stored, list) or len(stored) != row_count:
        return None
    if not all(
        isinstance(values, list) and all(isinstance(value, str) for value in values)
        for values in stored
    ):
        return None
    try:
        return entry["op"], [_deserialize(values) for values in stored]
    except _UNREADABLE:
        return None


def _serialize(row: CanonicalTransaction) -> list[str]:
    return [
        row.booked_at.isoformat(),
        row.account_id,
        row.counterparty_name,
        str(row.amount),
        row.currency,
        row.description,
        row.provider_transaction_ref,
    ]


def _deserialize(values: list[str]) -> CanonicalTransaction:
    booked_at, account_id, party, amount, currency, description, reference = values
    return CanonicalTransaction(
        booked_at=date.fromisoformat(booked_at),
        booking_month=booked_at[:7],
        account_id=account_id,
        counterparty_name=party,
        amount=Decimal(amount),
        currency=currency,
        description=description,
        direction="income" if Decimal(amount) >= 0 else "expense",
        provider_transaction_ref=reference,
    )
