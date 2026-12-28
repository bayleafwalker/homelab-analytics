"""A file that shares bookings with others: showing it, and a person's answers."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any

from fastapi import HTTPException

from apps.api.import_changes import ImportChanges
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
    UploadRefused,
)
from packages.domains.finance.pipelines.same_bookings import (
    Answers,
    answer_target,
    read_pair_answers,
)
from packages.pipelines.account_overlap import (
    LEFT_OUT,
    NEEDS_ANSWERS,
    UNREADABLE,
    AccountFile,
    Overlap,
    SeenIn,
    UnreadableImports,
    account_file,
    blocked_reason,
    booked_rows,
    books_accounts,
    overlap_of,
    own_file_refusal,
    read_stored_files,
    reference_conflict,
    undecided_files,
    waiting_files,
)
from packages.pipelines.runs_in_force import (
    SAME_BOOKING,
    find_run_in_force,
    taken_back_run_ids,
)
from packages.storage.change_record import ChangeConflict, ChangeRecord, ChangeRequest
from packages.storage.run_metadata import IngestionRunRecord

#: Held: nothing of it counts until a person has answered.
WAITING = "waiting"
#: Was held, and the same file counts now.
IMPORTED = "imported"
TAKEN_BACK = "taken_back"
COUNTS = "counts"

LOOK_AGAIN = "The questions have changed. Look at them again."
ANSWER_ALL = "Answer every question first."
ALREADY_IMPORTED = "This file is imported already, with the answers given then. Change them there."

logger = logging.getLogger("homelab_analytics.api")


class OverlappingFiles:
    def __init__(
        self,
        *,
        service: AccountTransactionService,
        changes: ImportChanges,
        land_again: Callable[[IngestionRunRecord, str | None], IngestionRunRecord],
    ) -> None:
        self._service = service
        self._runs = service.metadata_repository
        self._changes = changes
        self._land_again = land_again

    # -- showing -----------------------------------------------------------

    def open(self) -> list[dict[str, Any]]:
        """The files that count and still have a question."""
        return [
            {"run_id": entry.run.run_id, "file_name": entry.run.file_name, "questions": count}
            for entry, count in undecided_files(self._runs, self._service.blob_store)
        ]

    def waiting(self) -> list[dict[str, Any]]:
        """The files of which nothing counts until somebody decides."""
        return [
            {"run_id": run.run_id, "file_name": run.file_name, "bookings": run.row_count}
            for run in waiting_files(self._runs)
        ]

    def leave_out(self, run_id: str, *, actor: str, request_id: str) -> dict[str, Any]:
        """Import nothing of a waiting file and stop asking; it can be answered later."""
        run = self._runs.get_run(run_id)
        with self._service.blob_store.lock():
            if self._state(run)[0] != WAITING:
                raise HTTPException(status_code=409, detail=ALREADY_IMPORTED)
            records = self._runs.list_changes(LEFT_OUT, run_id)
            if not records:
                self._runs.record_change(
                    ChangeRequest(
                        target_kind=LEFT_OUT,
                        target_id=run_id,
                        value={"left_out": True},
                        actor=actor,
                        request_id=request_id,
                        prior_seq=0,
                    )
                )
        return self._result(run_id, WAITING, True)

    def show(self, run_id: str) -> dict[str, Any]:
        run = self._runs.get_run(run_id)
        state, counts_as = self._state(run)
        shown: dict[str, Any] = {
            "run_id": run_id,
            "file_name": run.file_name,
            "state": state,
            "imported_as": counts_as,
        }
        if state == IMPORTED:
            return shown
        overlap = self._overlap(run, state)
        return {
            **shown,
            "already": overlap.already,
            "new": overlap.new,
            # Of a file that counts already, both bookings of a question do.
            "undecided": len(overlap.questions) if state == COUNTS else 0,
            "questions": [
                {
                    "row": _row(question.row),
                    "candidates": [_row(candidate) for candidate in question.candidates],
                    "suggested": question.suggested,
                    "certain": question.certain,
                }
                for question in overlap.questions
            ],
            "repeated": [
                {
                    "rows": [_row(row) for row in group.rows],
                    "others": [_row(row) for row in group.others],
                    "choices": [
                        {
                            "bookings": number,
                            "answers": [{"row": row, "same_as": same} for row, same in said.items()],
                        }
                        for number, said in group.choices
                    ],
                    "months_open": group.months_open,
                }
                for group in overlap.repeated
            ],
            "pairs": [
                {"row": _row(row), "partner": _row(partner), "why": why}
                for row, partner, why in overlap.pairs
            ],
            "apart": [
                {"row": _row(row), "others": [_row(other) for other in others]}
                for row, others in overlap.apart
            ],
        }

    def _state(self, run: IngestionRunRecord) -> tuple[str, str | None]:
        if not books_accounts(run.header):
            raise HTTPException(status_code=409, detail="This file has no account bookings.")
        if run.passed:
            taken_back = run.run_id in taken_back_run_ids(self._runs)
            return (TAKEN_BACK if taken_back else COUNTS), None
        if blocked_reason(run) != NEEDS_ANSWERS:
            raise HTTPException(status_code=409, detail="This file is not waiting for an answer.")
        same = find_run_in_force(self._runs, run.sha256, run.dataset_name)
        return (IMPORTED, same.run_id) if same else (WAITING, None)

    def _overlap(self, run: IngestionRunRecord, state: str) -> Overlap:
        try:
            stored = booked_rows(self._runs, self._service.blob_store)
        except UnreadableImports as exc:
            refusal = exc.refusal()
            raise UploadRefused(refusal.message, refusal.run_id, refusal.reason) from exc
        own = next((entry.file for entry in stored if entry.run.run_id == run.run_id), None)
        others = [entry for entry in stored if entry.run.run_id != run.run_id]
        if own is None:
            own = self._own_file(run)
            conflict = reference_conflict(own, others)
            if conflict is not None:
                raise UploadRefused(conflict.message, conflict.run_id, conflict.reason)
        return overlap_of(
            own,
            [entry.file for entry in others],
            read_pair_answers(self._runs)[0],
            only_new=state != COUNTS,
        )

    def _own_file(self, run: IngestionRunRecord) -> AccountFile:
        try:
            files = read_stored_files(run, self._service.blob_store)
            if files.source is None:
                raise FileNotFoundError(run.run_id)
        except Exception as exc:  # Every store raises its own type.
            raise UploadRefused(
                own_file_refusal(run, "it can't be compared", exc), reason=UNREADABLE
            ) from exc
        return account_file(run.file_name, files.source, files.canonical)

    # -- answering ---------------------------------------------------------

    def answer(
        self,
        run_id: str,
        answers: dict[str, str | None],
        *,
        actor: str,
        request_id: str,
    ) -> dict[str, Any]:
        """Keep what was said and then import the file, or bring it back.

        ``answers``: for a row's key the booking that it is, or None for a new one.
        """
        run = self._runs.get_run(run_id)
        # Locked like an upload, so that the questions are the ones shown.
        with self._service.blob_store.lock():
            state, counts_as = self._state(run)
            records = self._runs.list_changes(SAME_BOOKING)
            repeated = any(record.request_id == request_id for record in records)
            if state != IMPORTED and not repeated:
                overlap = self._overlap(run, state)
                self._record(
                    dict(_said(overlap, answers, every=state != COUNTS)),
                    records,
                    actor=actor,
                    request_id=request_id,
                )
        if state == IMPORTED:
            # Saved, but perhaps stopped before its rows were loaded.
            updated = self._changes.finish(self._runs.get_run(str(counts_as)))
            if answers and not repeated:
                raise HTTPException(status_code=409, detail=ALREADY_IMPORTED)
            return self._result(str(counts_as), COUNTS, updated)
        if state == WAITING:
            try:
                landed = self._land_again(run, self._account(run))
            except Exception:
                counts = self._state(run)[1]
                if counts is None:
                    raise  # Not saved, so nothing was imported.
                logger.warning("answered import was stopped; finishing it", exc_info=True)
                return self._result(
                    counts, COUNTS, self._changes.finish(self._runs.get_run(counts))
                )
            again = landed.run_id if not landed.passed else None
            if again and blocked_reason(landed) != NEEDS_ANSWERS:
                counts = self._state(run)[1]  # Two clicks: the other one imported it.
                if counts is None:
                    raise UploadRefused(landed.issues[0].message)
                if answers and not repeated:
                    raise HTTPException(status_code=409, detail=ALREADY_IMPORTED)
                return self._result(counts, COUNTS, True)
            return self._result(landed.run_id, WAITING if again else COUNTS, True)
        if state == TAKEN_BACK:
            result = self._changes.change(
                run_id, in_force=True, actor=actor, request_id=request_id, reason=None
            )
            return self._result(run_id, COUNTS, result["figures_updated"])
        return self._result(run_id, COUNTS, self._changes.follow())

    def take_back(
        self, run_id: str, rows: list[str], *, actor: str, request_id: str
    ) -> dict[str, Any]:
        """Forget what was said about these rows; they are asked about again."""
        with self._service.blob_store.lock():
            answers, _ = read_pair_answers(self._runs)
            records = self._runs.list_changes(SAME_BOOKING)
            if not any(record.request_id == request_id for record in records):
                gone = {pair: None for pair in answers if set(pair) & set(rows)}
                if not gone:
                    raise HTTPException(status_code=409, detail=LOOK_AGAIN)
                self._record(gone, records, actor=actor, request_id=request_id)
        return self._result(run_id, COUNTS, self._changes.follow())

    def _record(
        self,
        said: Mapping[tuple[str, str], bool | None],
        records: list[ChangeRecord],
        *,
        actor: str,
        request_id: str,
    ) -> None:
        newest = {record.target_id: record.seq for record in records}
        for pair, same in sorted(said.items()):
            target = answer_target(*pair)
            try:
                self._runs.record_change(
                    ChangeRequest(
                        target_kind=SAME_BOOKING,
                        target_id=target,
                        value=None if same is None else {"same": same},
                        actor=actor,
                        request_id=request_id,
                        prior_seq=newest.get(target, 0),
                    )
                )
            except (ChangeConflict, ValueError) as exc:
                raise HTTPException(status_code=409, detail=LOOK_AGAIN) from exc

    def _account(self, run: IngestionRunRecord) -> str | None:
        """The name typed at the upload: a bank export does not say it itself."""
        rows = read_stored_files(run, self._service.blob_store).rows
        return rows[0].account_id if rows else None

    def _result(self, run_id: str, state: str, updated: bool) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "state": state,
            "figures_updated": updated,
            # In any file: an answer here can leave a question elsewhere.
            "undecided": self._changes.undecided(),
        }


def _said(
    overlap: Overlap, answers: dict[str, str | None], *, every: bool
) -> Answers:
    """The answers per possible pair; refuses what the questions do not offer."""
    questions = {question.row.key: question for question in overlap.questions}
    pairs = {row.key: partner.key for row, partner, _ in overlap.pairs}
    if every and questions.keys() - answers.keys():
        raise HTTPException(status_code=409, detail=ANSWER_ALL)
    chosen = [other for other in answers.values() if other]
    if len(chosen) != len(set(chosen)):
        raise HTTPException(
            status_code=409, detail="One booking can be the same as only one other."
        )
    said: Answers = {}
    for key, other in answers.items():
        if key in questions:
            offered = [candidate.key for candidate in questions[key].candidates]
            if other is None:
                said.update({overlap.pair_of(key, candidate): False for candidate in offered})
            elif other in offered:
                said[overlap.pair_of(key, other)] = True
            else:
                raise HTTPException(status_code=409, detail=LOOK_AGAIN)
        elif key in pairs and other is None:
            said[overlap.pair_of(key, pairs[key])] = False
        else:
            raise HTTPException(status_code=409, detail=LOOK_AGAIN)
    return said


def _row(row: SeenIn) -> dict[str, Any]:
    return {
        "key": row.key,
        "booked_at": row.booked_at.isoformat(),
        "payee": row.payee,
        "amount": f"{row.amount:.2f}",
        "currency": row.currency,
        "file_name": row.file_name,
    }


