"""An OP export and a plain CSV never both count one account on the same dates.

Nothing can tell whether their rows are the same bookings. The kind is that of
the uploaded file, not of its columns: a plain CSV may carry references of its
own. An OP export covers its first to its last booking date, per account.

A stored run whose files cannot be read stops the check, and with it every
account import: leaving it out would let its bookings be counted twice.
"""

from __future__ import annotations

import hashlib
import json
import logging
import unicodedata
from dataclasses import dataclass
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
INDEX_PATH = "account_transactions/booked-rows.json"
#: The warehouse stores amounts as DECIMAL(18,4).
_AMOUNT_LIMIT = Decimal(10) ** 14
_UNREADABLE = (ValueError, ArithmeticError, KeyError, TypeError, AttributeError)

#: Why an import is refused when a stored file cannot be read, as opposed to a
#: duplicate or an overlap. Nothing says that the other import is a mistake.
UNREADABLE = "unreadable"
UNREADABLE_ISSUE = "unreadable_import"
PUT_FILES_BACK = (
    "Put the stored files back and try again: run copy-s3-files if they are still in "
    "the S3 or MinIO storage used before (\"Coming from the MinIO example\" in "
    "infra/examples/README.md), or restore them from a backup."
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BookedImport:
    """A run that counts, with what it books."""

    run: IngestionRunRecord
    is_export: bool
    rows: list[CanonicalTransaction]


@dataclass(frozen=True)
class Refusal:
    message: str
    #: The import in the way; taking it back is the next step, unless unreadable.
    run_id: str
    reason: str | None = None

    @property
    def issue_code(self) -> str:
        return UNREADABLE_ISSUE if self.reason == UNREADABLE else "overlapping_account_period"


class UnreadableImports(Exception):
    """Stored runs in force whose files are missing or damaged."""

    def __init__(self, runs: list[IngestionRunRecord]) -> None:
        super().__init__(", ".join(run.run_id for run in runs))
        self.runs = runs

    def refusal(self) -> Refusal:
        """Also shown when an import is brought back, so not only about uploads."""
        first = describe_import(self.runs[0], [])
        more = f" (and {len(self.runs) - 1} more)" if len(self.runs) > 1 else ""
        return Refusal(
            f"Nothing was changed: the stored file of {first}{more}, can't be read, so "
            f"nobody can tell whether bookings would be counted twice. {PUT_FILES_BACK} "
            "If the file is gone for good, or was wrong from the start, the last resort is "
            "to take that import back; without a readable file that can't be undone.",
            self.runs[0].run_id,
            UNREADABLE,
        )


def blocked_reason(run: IngestionRunRecord) -> str | None:
    """UNREADABLE if a landed run was refused for that, else None."""
    return UNREADABLE if any(i.code == UNREADABLE_ISSUE for i in run.issues) else None


def own_file_refusal(run: IngestionRunRecord, consequence: str) -> str:
    return (
        f"Nothing was changed: the stored file of {describe_import(run, [])}, "
        f"can't be read, so {consequence}. {PUT_FILES_BACK}"
    )


def describe_import(run: IngestionRunRecord, rows: list[CanonicalTransaction]) -> str:
    """For example "export.csv, imported 24 Dec 2026 under Joint"."""
    day = f"{run.created_at.day} {run.created_at:%b %Y}"
    accounts = list(dict.fromkeys(row.account_id for row in rows))
    under = accounts[0] if len(accounts) == 1 else f"{len(accounts)} accounts"
    return f"{run.file_name}, imported {day}" + (f" under {under}" if accounts else "")


def next_step(booked: BookedImport) -> str:
    return (
        f"They are in {describe_import(booked.run, booked.rows)}. If that import was "
        "the mistake, take it back and upload this file again."
    )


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


@dataclass(frozen=True)
class StoredFiles:
    #: The upload, or None if it is gone and only its converted copy is left.
    source: bytes | None
    #: What is booked: the converted copy, or the upload itself.
    canonical: bytes
    converted: bool
    rows: list[CanonicalTransaction]


def read_stored_files(run: IngestionRunRecord, blob_store: BlobStore) -> StoredFiles:
    """The files of an account import; raises unless they are whole.

    An emptied or cut-off CSV still parses, only with fewer rows, so parsing
    proves nothing. Every release recorded the checksum and the row count.
    """
    manifest = json.loads(blob_store.read_bytes(run.manifest_path).decode("utf-8"))
    canonical_path = manifest.get("canonical_path")
    source = None
    try:
        source = blob_store.read_bytes(run.raw_path)
    except Exception:
        # A mapped file may carry references without being an export, so the
        # copy alone does not tell its kind; a converted export's does.
        if not canonical_path or (manifest.get("context") or {}).get("column_mapping_id"):
            raise
    # Without a recorded checksum there is nothing to compare; no release did that.
    if source is not None and run.sha256 and hashlib.sha256(source).hexdigest() != run.sha256:
        raise ValueError("the upload is not as it was recorded")
    if not canonical_path:
        assert source is not None
        return StoredFiles(source, source, False, load_canonical_transactions_bytes(source))
    canonical = blob_store.read_bytes(canonical_path)
    rows = load_canonical_transactions_bytes(canonical)
    # It has no checksum of its own. Every converter ends the last line and
    # closes its quotes, so a file cut inside its last row shows too.
    cut = not canonical.endswith(b"\n") or canonical.count(b'"') % 2
    if cut or len(rows) != run.row_count:
        raise ValueError("the converted copy is not whole")
    return StoredFiles(source, canonical, True, rows)


def booked_rows(
    metadata_repository: RunMetadataStore, blob_store: BlobStore
) -> list[BookedImport]:
    """Every account run in force; raises UnreadableImports unless all can be read."""
    # Here, because the landing service imports this module.
    from packages.pipelines.runs_in_force import runs_in_force

    runs = [
        run
        for run in runs_in_force(metadata_repository)
        if books_accounts(run.header)
    ]
    index_locator = blob_store.locate(INDEX_PATH)
    try:
        index = json.loads(blob_store.read_bytes(index_locator))
    except Exception:  # Missing or damaged: every store raises its own type.
        index = {}
    if not isinstance(index, dict):
        index = {}
    changed = False
    result = []
    unreadable = []
    for run in runs:
        entry = _load_entry(index.get(run.run_id), run.row_count)
        if entry is None:
            try:
                entry = _read_run(run, blob_store)
            except Exception:  # As above, and whatever a damaged file raises.
                logger.warning(
                    "stored run cannot be read; account imports are refused",
                    extra={"run_id": run.run_id},
                    exc_info=True,
                )
                unreadable.append(run)
                continue
            index[run.run_id] = {"op": entry[0], "rows": [_serialize(r) for r in entry[1]]}
            changed = True
        result.append(BookedImport(run, *entry))
    if changed:
        blob_store.write_bytes(INDEX_PATH, json.dumps(index).encode("utf-8"))
    if unreadable:
        raise UnreadableImports(unreadable)
    return result


def overlap_refusal(
    source: bytes,
    canonical: bytes,
    header: list[str],
    metadata_repository: RunMetadataStore,
    blob_store: BlobStore,
) -> Refusal | None:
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
    try:
        stored = booked_rows(metadata_repository, blob_store)
    except UnreadableImports as exc:
        return exc.refusal()
    if any(entry.is_export == export and entry.rows == incoming for entry in stored):
        return None  # A repeat books nothing new; duplicate handling takes it.
    other = [entry for entry in stored if entry.is_export != export]
    if export:
        return _export_over_plain(incoming, other)
    return _plain_over_export(incoming, other)


def _account_key(account_id: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", account_id).split()).casefold()


def _plain_over_export(
    incoming: list[CanonicalTransaction], stored: list[BookedImport]
) -> Refusal | None:
    covered: dict[str, list[tuple]] = {}
    for entry in stored:
        dates: dict[str, list] = {}
        for row in entry.rows:
            dates.setdefault(_account_key(row.account_id), []).append(row.booked_at)
        for key, days in dates.items():
            covered.setdefault(key, []).append((min(days), max(days), entry))
    hits = [
        (row.account_id, period[:2], period[2])
        for row in incoming
        for period in covered.get(_account_key(row.account_id), ())
        if period[0] <= row.booked_at <= period[1]
    ]
    if not hits:
        return None
    account, _, booked = hits[0]
    periods = sorted(
        {period for name, period, _ in hits if _account_key(name) == _account_key(account)}
    )
    listed = ", ".join(f"{first} to {last}" for first, last in periods)
    return Refusal(
        f"Nothing was imported: account '{account}' already has an OP export covering "
        f"{listed}, and this file has bookings in that period which could be counted "
        "twice. Remove the rows from that period and upload again. "
        f"{next_step(booked)}",
        booked.run.run_id,
    )


def _export_over_plain(
    incoming: list[CanonicalTransaction], stored: list[BookedImport]
) -> Refusal | None:
    dates: dict[str, list] = {}
    names: dict[str, str] = {}
    for row in incoming:
        key = _account_key(row.account_id)
        dates.setdefault(key, []).append(row.booked_at)
        names[key] = row.account_id
    for key, days in dates.items():
        first, last = min(days), max(days)
        hits = [
            (entry, (row.booked_at, row.counterparty_name, row.amount))
            for entry in stored
            for row in entry.rows
            if _account_key(row.account_id) == key
            and first <= row.booked_at <= last
        ]
        unreferenced = {row for _, row in hits}
        if unreferenced:
            return Refusal(
                f"Nothing was imported: account '{names[key]}' already has "
                f"{len(unreferenced)} bookings without a bank reference between "
                f"{first} and {last}, and importing this file could count them twice. "
                f"Export a period that starts after "
                f"{max(row[0] for row in unreferenced)} and upload that. "
                f"{next_step(hits[0][0])}",
                hits[0][0].run.run_id,
            )
    return None


def _read_run(
    run: IngestionRunRecord, blob_store: BlobStore
) -> tuple[bool, list[CanonicalTransaction]]:
    stored = read_stored_files(run, blob_store)
    if stored.source is not None:
        return is_op_export(stored.source), stored.rows
    # The original is gone: only an export has a reference on every row.
    return all(row.provider_transaction_ref for row in stored.rows), stored.rows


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
