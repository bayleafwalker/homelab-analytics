"""What an account file has in common with the files that count.

An OP export and a plain CSV can hold the same bookings. ``booking_pairs`` tells
which ones are; a file with rows it can't tell about is held until a person has
answered, and nothing of it counts before that. The kind is that of the uploaded
file, not of its columns: a plain CSV may carry references of its own.

A stored run whose files cannot be read stops the check, and with it every
account import: leaving it out would let its bookings be counted twice.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from packages.domains.finance.pipelines.account_transactions import (
    CanonicalTransaction,
    load_canonical_transactions_bytes,
)
from packages.domains.finance.pipelines.booking_pairs import (
    SAME_REFERENCE,
    Booking,
    Doubt,
    Pairing,
    pair_bookings,
    plain_text,
    side_of,
)
from packages.domains.finance.pipelines.op_account_export import is_op_export
from packages.pipelines.identity_strategy import resolve_entity_key
from packages.pipelines.stored_files import OriginalUnreadable, read_whole_files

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
#: Why a file is held: a person has to say which of its rows are here already,
#: or asked to see that first. Not a fault of the file.
NEEDS_ANSWERS = "needs_answers"
#: ``change_record.target_kind`` of a held file that a person left out; the target
#: is its run id. It can still be answered.
LEFT_OUT = "left_out_file"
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

    @property
    def file(self) -> AccountFile:
        return AccountFile(self.run.file_name, self.is_export, self.rows)


@dataclass(frozen=True)
class Refusal:
    message: str
    #: The import in the way; taking it back is the next step, unless unreadable.
    run_id: str | None
    reason: str | None = None

    @property
    def issue_code(self) -> str:
        if self.reason == UNREADABLE:
            return UNREADABLE_ISSUE
        return self.reason or "overlapping_account_period"


class UnreadableImports(Exception):
    """Stored runs in force whose files are missing or damaged."""

    def __init__(self, runs: list[IngestionRunRecord], first_cause: Exception) -> None:
        super().__init__(", ".join(run.run_id for run in runs))
        self.runs = runs
        self.first_cause = first_cause

    def refusal(self) -> Refusal:
        """Also shown when an import is brought back, so not only about uploads."""
        first = describe_import(self.runs[0], [])
        more = f" (and {len(self.runs) - 1} more)" if len(self.runs) > 1 else ""
        return Refusal(
            f"Nothing was changed: the {_which_file(self.first_cause)} of {first}{more}, can't be read, so "
            f"nobody can tell whether bookings would be counted twice. {PUT_FILES_BACK} "
            "If the file is gone for good, or was wrong from the start, the last resort is "
            "to take that import back; without a readable file that can't be undone.",
            self.runs[0].run_id,
            UNREADABLE,
        )


def blocked_reason(run: IngestionRunRecord) -> str | None:
    """Why a landed run was not imported, where the next step depends on it."""
    codes = {issue.code for issue in run.issues}
    if UNREADABLE_ISSUE in codes:
        return UNREADABLE
    return NEEDS_ANSWERS if NEEDS_ANSWERS in codes else None


def _which_file(cause: Exception | None) -> str:
    return "original upload" if isinstance(cause, OriginalUnreadable) else "stored file"


def own_file_refusal(
    run: IngestionRunRecord, consequence: str, cause: Exception | None = None
) -> str:
    return (
        f"Nothing was changed: the {_which_file(cause)} of {describe_import(run, [])}, "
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
    """The files of an account import; raises unless they are whole."""
    files = read_whole_files(run, blob_store)
    rows = load_canonical_transactions_bytes(files.canonical)
    return StoredFiles(files.source, files.canonical, files.converted, rows)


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
    causes: list[Exception] = []
    for run in runs:
        entry = _load_entry(index.get(run.run_id), run.row_count)
        if entry is None:
            try:
                entry = _read_run(run, blob_store)
            except Exception as exc:  # As above, and whatever a damaged file raises.
                logger.warning(
                    "stored run cannot be read; account imports are refused",
                    extra={"run_id": run.run_id},
                    exc_info=True,
                )
                unreadable.append(run)
                causes.append(exc)
                continue
            index[run.run_id] = {"op": entry[0], "rows": [_serialize(r) for r in entry[1]]}
            changed = True
        result.append(BookedImport(run, _is_export(entry[0], entry[1]), entry[1]))
    if changed:
        blob_store.write_bytes(INDEX_PATH, json.dumps(index).encode("utf-8"))
    if unreadable:
        raise UnreadableImports(unreadable, causes[0])
    return result


@dataclass(frozen=True)
class AccountFile:
    """What is compared of a file, whether or not it was imported."""

    file_name: str
    is_export: bool
    rows: list[CanonicalTransaction]


def account_file(file_name: str, source: bytes, canonical: bytes) -> AccountFile:
    rows = load_canonical_transactions_bytes(canonical)
    return AccountFile(file_name, _is_export(is_op_export(source), rows), rows)


def _is_export(from_bank: bool, rows: list[CanonicalTransaction]) -> bool:
    """A bank export whose references a column mapping dropped is a plain file."""
    return from_bank and all(row.provider_transaction_ref for row in rows)


def _bookings_of(file: AccountFile) -> list[tuple[Booking, CanonicalTransaction]]:
    """The file's rows with the keys that the warehouse gives them, in file order."""
    # Here, because the models load the warehouse store.
    from packages.domains.finance.pipelines.same_bookings import FileRow, bookings_of_file
    from packages.domains.finance.pipelines.transaction_models import (
        BANK_TRANSACTION_IDENTITY_STRATEGY,
    )

    kept: list[CanonicalTransaction] = []
    rows = []
    for row in file.rows:
        fields = {
            "booked_at": row.booked_at.isoformat(),
            "account_id": row.account_id,
            "counterparty_name": row.counterparty_name,
            "amount": str(row.amount),
            "currency": row.currency,
            "provider_transaction_ref": row.provider_transaction_ref,
        }
        with suppress(ValueError):  # A row without a payee has no identity.
            result = resolve_entity_key(fields, BANK_TRANSACTION_IDENTITY_STRATEGY)
            kept.append(row)
            rows.append(
                FileRow(
                    row.booked_at,
                    row.account_id,
                    row.counterparty_name,
                    row.amount,
                    row.currency,
                    result.entity_key if result.match_tier == 1 else None,
                )
            )
    return list(zip(bookings_of_file(rows, is_export=file.is_export), kept, strict=True))


@dataclass(frozen=True)
class SeenIn:
    """One booking as one file has it."""

    key: str
    booked_at: date
    payee: str
    amount: Decimal
    currency: str
    file_name: str


@dataclass(frozen=True)
class Question:
    row: SeenIn
    #: What it may be the same as, nearest day first.
    candidates: tuple[SeenIn, ...]
    suggested: str | None
    #: The suggestion gives the right sums, whichever rows belong together. If
    #: not, there is none, and only a person knows.
    certain: bool = False


@dataclass(frozen=True)
class Repeated:
    """Equal amounts of which only a person knows how many there were."""

    #: The rows that are asked about, and those they may be the same as.
    rows: tuple[SeenIn, ...]
    others: tuple[SeenIn, ...]
    #: For each possible number of bookings, what each row is then the same as.
    choices: tuple[tuple[int, dict[str, str | None]], ...]
    #: The total is right with the right number, but perhaps not each month.
    months_open: bool


@dataclass(frozen=True)
class Overlap:
    """One file beside the others that count."""

    #: Its bookings that are in another file too, and those that are in none.
    already: int
    new: int
    questions: tuple[Question, ...]
    #: Questions, by their rows, that one number answers together.
    repeated: tuple[Repeated, ...]
    #: Pairs of bookings with something to look at: (row, partner, why).
    pairs: tuple[tuple[SeenIn, SeenIn, str], ...]
    #: What a person said is not the same as others that count.
    apart: tuple[tuple[SeenIn, tuple[SeenIn, ...]], ...]
    is_export: bool

    def pair_of(self, row_key: str, other_key: str) -> tuple[str, str]:
        """In the order in which an answer is stored."""
        return (other_key, row_key) if self.is_export else (row_key, other_key)


def overlap_of(
    file: AccountFile,
    others: list[AccountFile],
    answers: Mapping[tuple[str, str], bool],
    *,
    only_new: bool = False,
) -> Overlap:
    """What ``file`` shares with ``others``.

    ``only_new``: leave out what was open without it. Its own rows and those of
    other files of its kind are asked about; the candidates are of the other kind.
    """
    shown: dict[str, SeenIn] = {}
    keyed: list[tuple[bool, list[Booking]]] = []
    for each in (file, *others):
        found = _bookings_of(each)
        keyed.append((each.is_export, [booking for booking, _ in found]))
        for booking, row in found:
            shown.setdefault(
                booking.key,
                SeenIn(
                    booking.key,
                    row.booked_at,
                    row.counterparty_name,
                    row.amount,
                    row.currency,
                    each.file_name,
                ),
            )
    (_, own), *rest = keyed
    mine = {booking.key for booking in own}
    before, after = _pairing(rest, answers), _pairing(keyed, answers)
    side = 1 if file.is_export else 0
    earlier = {doubt.options for doubt in before.doubts}
    doubts = [
        doubt
        for doubt in after.doubts
        if (doubt.options not in earlier if only_new else any(o[side] in mine for o in doubt.options))
    ]
    known = mine & {
        booking.key for kind, found in rest if kind == file.is_export for booking in found
    }
    pairs = []
    for pair in after.pairs:
        ours, theirs = (pair.export, pair.plain) if file.is_export else (pair.plain, pair.export)
        if ours in mine:
            known.add(ours)
            if pair.why != SAME_REFERENCE:
                pairs.append((shown[ours], shown[theirs], pair.why))
    asked = {option[side] for doubt in doubts for option in doubt.options}
    apart: dict[str, list[SeenIn]] = defaultdict(list)
    for answered, same in sorted(answers.items()):
        if not same and answered[side] in mine and answered[1 - side] in shown:
            apart[answered[side]].append(shown[answered[1 - side]])
    return Overlap(
        already=len(known),
        new=len(mine - known - asked),
        questions=tuple(_questions(doubts, side, shown)),
        repeated=tuple(_repeated(doubts, side, shown)),
        pairs=tuple(sorted(pairs, key=lambda p: (p[0].booked_at, p[0].payee, p[0].key))),
        apart=tuple(
            (shown[key], tuple(others))
            for key, others in sorted(
                apart.items(), key=lambda item: (shown[item[0]].booked_at, item[0])
            )
        ),
        is_export=file.is_export,
    )


def open_overlaps(
    stored: list[BookedImport], answers: Mapping[tuple[str, str], bool]
) -> list[tuple[BookedImport, int]]:
    """The plain files with bookings that nobody has decided, and how many."""
    keyed = [(entry, [b for b, _ in _bookings_of(entry.file)]) for entry in stored]
    doubts = _pairing([(entry.is_export, found) for entry, found in keyed], answers).doubts
    asked = {plain for doubt in doubts for plain, _ in doubt.options}
    counts = [
        (entry, len(asked & {booking.key for booking in found}))
        for entry, found in keyed
        if not entry.is_export
    ]
    return [(entry, count) for entry, count in counts if count]


def undecided_files(
    metadata_repository: RunMetadataStore, blob_store: BlobStore
) -> list[tuple[BookedImport, int]]:
    from packages.domains.finance.pipelines.same_bookings import read_pair_answers

    try:
        stored = booked_rows(metadata_repository, blob_store)
    except UnreadableImports:
        return []  # The refusal of the next upload says so.
    return open_overlaps(stored, read_pair_answers(metadata_repository)[0])


def waiting_files(metadata_repository: RunMetadataStore) -> list[IngestionRunRecord]:
    """Held files that nobody has decided about or left out, the newest upload of each."""
    left_out = {
        record.target_id
        for record in metadata_repository.list_changes(LEFT_OUT)
        if (record.value or {}).get("left_out")
    }
    runs = metadata_repository.list_runs()
    # Also if it was taken back later: then somebody has decided.
    imported = {(run.dataset_name, run.sha256) for run in runs if run.passed}
    waiting: dict[tuple[str, str], IngestionRunRecord] = {}
    for run in sorted(runs, key=lambda run: run.created_at):
        same = run.dataset_name, run.sha256
        if blocked_reason(run) == NEEDS_ANSWERS and same not in imported:
            if run.run_id in left_out:
                waiting.pop(same, None)
            else:
                waiting[same] = run
    return list(waiting.values())


def _pairing(
    files: list[tuple[bool, list[Booking]]], answers: Mapping[tuple[str, str], bool]
) -> Pairing:
    plain, export = (
        side_of(bookings for kind, bookings in files if kind == wanted)
        for wanted in (False, True)
    )
    return pair_bookings(plain, export, answers)


def _questions(doubts: list[Doubt], side: int, shown: dict[str, SeenIn]) -> list[Question]:
    questions = []
    for doubt in doubts:
        suggested = {pair[side]: pair[1 - side] for pair in doubt.suggested or ()}
        for key in {option[side] for option in doubt.options}:
            row = shown[key]
            candidates = [shown[o[1 - side]] for o in doubt.options if o[side] == key]
            candidates.sort(key=lambda c: (abs(c.booked_at - row.booked_at), c.booked_at, c.key))  # noqa: B023
            questions.append(Question(row, tuple(candidates), suggested.get(key), doubt.suggested is not None))
    return sorted(questions, key=lambda q: (q.row.booked_at, q.row.payee, q.row.key))


def _repeated(doubts: list[Doubt], side: int, shown: dict[str, SeenIn]) -> list[Repeated]:
    found = []
    for doubt in doubts:
        rows, others = (
            tuple(
                sorted(
                    (shown[key] for key in {option[which] for option in doubt.options}),
                    key=lambda row: (row.booked_at, row.payee, row.key),
                )
            )
            for which in (side, 1 - side)
        )
        # Of two rows the plain question is easier: the same or not?
        if doubt.suggested is not None or not doubt.choices or len(rows) + len(others) < 3:
            continue
        choices = []
        for number, same in doubt.choices:
            partner = {pair[side]: pair[1 - side] for pair in same}
            choices.append((number, {row.key: partner.get(row.key) for row in rows}))
        found.append(Repeated(rows, others, tuple(choices), doubt.months_open))
    return sorted(found, key=lambda r: (r.rows[0].booked_at, r.rows[0].payee, r.rows[0].key))


def overlap_refusal(
    source: bytes,
    canonical: bytes,
    header: list[str],
    metadata_repository: RunMetadataStore,
    blob_store: BlobStore,
    *,
    show_first: bool = False,
) -> Refusal | None:
    """Why these bookings can't be imported now, or None if they can.

    ``source`` is the uploaded file, which says whether it is an OP export.
    ``show_first``: also stop when there is nothing to ask but rows are here
    already, so that a person sees it before anything is imported.
    """
    from packages.domains.finance.pipelines.same_bookings import read_pair_answers

    if not books_accounts(header):
        return None
    try:
        incoming = account_file("this file", source, canonical)
    except _UNREADABLE:
        return None  # It cannot be booked either.
    try:
        stored = booked_rows(metadata_repository, blob_store)
    except UnreadableImports as exc:
        return exc.refusal()
    conflict = reference_conflict(incoming, stored)
    if conflict is not None:
        return conflict
    if not show_first and all(e.is_export == incoming.is_export for e in stored):
        return None
    found = overlap_of(
        incoming,
        [entry.file for entry in stored],
        read_pair_answers(metadata_repository)[0],
        only_new=True,
    )
    if found.questions:
        count = len(found.questions)
        rows = "1 booking" if count == 1 else f"{count} bookings"
        return Refusal(
            f"Nothing was imported yet: {rows} may already be here from another file "
            f"({found.questions[0].candidates[0].file_name}). Open this import and say "
            "which ones are the same.",
            None,
            NEEDS_ANSWERS,
        )
    if show_first and found.already:
        return Refusal(
            f"Nothing was imported yet: {found.already} of its bookings are already here. "
            "Look at the summary and import the rest.",
            None,
            NEEDS_ANSWERS,
        )
    return None


def reference_conflict(
    incoming: AccountFile, stored: list[BookedImport]
) -> Refusal | None:
    """A reference that is here with another amount, or under another spelling.

    Loading such a row would skip it or count it twice, without a word.
    """
    booked: dict[tuple[str, str], list[CanonicalTransaction]] = defaultdict(list)
    for row in incoming.rows:
        if row.provider_transaction_ref:
            booked[plain_text(row.account_id), row.provider_transaction_ref].append(row)
    for entry in stored:
        # Two files of one kind are never compared: their keys say what is the same.
        if entry.is_export == incoming.is_export:
            continue
        for row in entry.rows:
            key = (plain_text(row.account_id), row.provider_transaction_ref)
            for other in booked.get(key, ()) if row.provider_transaction_ref else ():
                if other.amount != row.amount:
                    return Refusal(
                        "Nothing was imported: a booking reference in this file is "
                        f"already imported with a different amount. {next_step(entry)}",
                        entry.run.run_id,
                    )
                if other.account_id != row.account_id:
                    return Refusal(
                        "These bookings are already imported under the account "
                        f"'{row.account_id}' (one on {row.booked_at}). Use that name. "
                        f"{next_step(entry)}",
                        entry.run.run_id,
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
