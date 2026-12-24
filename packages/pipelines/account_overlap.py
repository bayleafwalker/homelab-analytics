"""An OP export and a plain CSV never both count one account on the same dates.

Rows with a bank reference come from an OP export and rows without one from a
plain CSV; nothing can tell whether they are the same bookings. A run with
references covers its first to its last booking date, per account.
"""

from __future__ import annotations

import json
import unicodedata
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from packages.domains.finance.pipelines.account_transactions import (
    CanonicalTransaction,
    load_canonical_transactions_bytes,
)

if TYPE_CHECKING:  # The landing service imports this module.
    from packages.storage.blob import BlobStore
    from packages.storage.run_metadata import IngestionRunRecord, RunMetadataStore

#: A run with these columns books account transactions, whatever its dataset.
_ACCOUNT_COLUMNS = frozenset(
    {"booked_at", "account_id", "counterparty_name", "amount", "currency"}
)
#: Derived from the runs, so that each is read once; safe to delete.
_INDEX_PATH = "account_transactions/booked-rows.json"


def booked_rows(
    metadata_repository: RunMetadataStore, blob_store: BlobStore
) -> list[list[CanonicalTransaction]]:
    """The bookings of every passed account run, one list per run."""
    runs = [
        run
        for run in metadata_repository.list_runs()
        if run.passed and _ACCOUNT_COLUMNS <= set(run.header)
    ]
    index_locator = blob_store.locate(_INDEX_PATH)
    try:
        index = json.loads(blob_store.read_bytes(index_locator))
    except Exception:  # Missing or damaged: every store raises its own type.
        index = {}
    changed = False
    result = []
    for run in runs:
        stored = index.get(run.run_id)
        if stored is None:
            try:
                rows = _read_run(run, blob_store)
            except (KeyError, ValueError, ArithmeticError, OSError):
                if run.dataset_name == "account_transactions":
                    raise
                continue  # Another dataset that only shares the column names.
            index[run.run_id] = [_serialize(row) for row in rows]
            changed = True
        else:
            rows = [_deserialize(row) for row in stored]
        result.append(rows)
    if changed:
        blob_store.write_bytes(_INDEX_PATH, json.dumps(index).encode("utf-8"))
    return result


def overlap_refusal(
    canonical: bytes,
    header: list[str],
    metadata_repository: RunMetadataStore,
    blob_store: BlobStore,
) -> str | None:
    """Why these bookings would be counted twice, or None if they would not."""
    if not _ACCOUNT_COLUMNS <= set(header):
        return None
    try:
        incoming = load_canonical_transactions_bytes(canonical)
    except (ValueError, ArithmeticError):
        return None  # It cannot be booked either.
    stored = booked_rows(metadata_repository, blob_store)
    if incoming in stored:
        return None  # A repeat books nothing new; duplicate handling takes it.
    return _plain_over_export(incoming, stored) or _export_over_plain(incoming, stored)


def _account_key(account_id: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", account_id).split()).casefold()


def _plain_over_export(
    incoming: list[CanonicalTransaction], stored: list[list[CanonicalTransaction]]
) -> str | None:
    covered: dict[str, list[tuple]] = {}
    for rows in stored:
        dates: dict[str, list] = {}
        for row in rows:
            if row.provider_transaction_ref:
                dates.setdefault(_account_key(row.account_id), []).append(row.booked_at)
        for key, days in dates.items():
            covered.setdefault(key, []).append((min(days), max(days)))
    hits = [
        (row.account_id, period)
        for row in incoming
        if not row.provider_transaction_ref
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
        if row.provider_transaction_ref:
            key = _account_key(row.account_id)
            dates.setdefault(key, []).append(row.booked_at)
            names[key] = row.account_id
    for key, days in dates.items():
        first, last = min(days), max(days)
        unreferenced = {
            (row.booked_at, row.counterparty_name, row.amount)
            for rows in stored
            for row in rows
            if not row.provider_transaction_ref
            and _account_key(row.account_id) == key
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
) -> list[CanonicalTransaction]:
    manifest = json.loads(blob_store.read_bytes(run.manifest_path).decode("utf-8"))
    source = manifest.get("canonical_path") or run.raw_path
    return load_canonical_transactions_bytes(blob_store.read_bytes(source))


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
