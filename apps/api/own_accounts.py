"""Answering "is this account yours?", and taking the answer back."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from apps.api.import_changes import ALREADY_CHANGED, ImportChanges
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.domains.finance.pipelines.own_numbers import (
    BROUGHT_BACK,
    Answer,
    describe_answers,
    number_at,
    open_questions,
    preview_own_account,
    read_answers,
)
from packages.pipelines.imported_files import on_warehouse
from packages.pipelines.runs_in_force import OWN_ACCOUNT
from packages.storage.change_record import ChangeConflict, ChangeRequest

ALREADY_ANSWERED = "This was already answered."
NO_QUESTION = "There is no question about this payment any more."


class OwnAccounts:
    def __init__(
        self,
        *,
        service: AccountTransactionService,
        transformation_service: Any,
        changes: ImportChanges,
    ) -> None:
        self._service = service
        self._runs = service.metadata_repository
        self._transformation = transformation_service
        self._changes = changes

    def overview(self) -> dict[str, Any]:
        if self._transformation is None:
            return {"questions": [], "answers": []}

        def read(service: Any) -> dict[str, Any]:
            return {
                "questions": [
                    {k: v for k, v in question.items() if k not in ("number", "first")}
                    for question in open_questions(self._service, service)
                ],
                "answers": describe_answers(self._service, service),
            }

        return on_warehouse(self._transformation, "own_accounts.read", read, write=False)

    def preview(self, run_id: str, row_number: int, account_id: str) -> dict[str, Any]:
        """The months "yes" would change, by doing it and undoing it."""
        number = self._number(run_id, row_number)
        self._changes.settle()
        self._offered(number, account_id)
        return {
            "months": on_warehouse(
                self._transformation,
                "own_accounts.preview",
                lambda service: preview_own_account(
                    self._service, service, number, account_id
                ),
                write=True,
            )
        }

    def answer(
        self,
        run_id: str,
        row_number: int,
        *,
        own: bool,
        account_id: str | None,
        actor: str,
        request_id: str,
    ) -> dict[str, Any]:
        if own and not account_id:
            raise HTTPException(status_code=400, detail="Choose an account.")
        number = self._number(run_id, row_number)
        # Locked like other changes, so that one number gets one answer.
        with self._service.blob_store.lock():
            existing = next((a for a in read_answers(self._runs) if a.number == number), None)
            if existing is not None and existing.value is not None:
                repeat = existing.records[-1].request_id == request_id
                said = (existing.value.get("own"), existing.value.get("account_id"))
                if not repeat or said != (own, account_id if own else None):
                    raise HTTPException(status_code=409, detail=ALREADY_ANSWERED)
                answer_id = existing.target_id
            else:
                if existing and any(r.request_id == request_id for r in existing.records):
                    raise HTTPException(status_code=409, detail=ALREADY_CHANGED)
                offered = self._offered(number, account_id if own else None)
                answer_id = existing.target_id if existing else uuid4().hex
                self._record(
                    answer_id,
                    {"number": number, "account_id": offered, "own": own},
                    actor=actor,
                    request_id=request_id,
                    prior_seq=existing.records[-1].seq if existing else 0,
                )
        return self._result(answer_id, "Saved.")

    def change(
        self, answer_id: str, *, in_force: bool, actor: str, request_id: str
    ) -> dict[str, Any]:
        """Take an answer back, or bring it back."""
        with self._service.blob_store.lock():
            answer = self._answer(answer_id)
            repeated = any(r.request_id == request_id for r in answer.records)
            # A repeat is fine, unless somebody changed it again in between.
            if repeated != ((answer.value is not None) == in_force):
                raise HTTPException(status_code=409, detail=ALREADY_CHANGED)
            if not repeated:
                self._record(
                    answer_id,
                    answer.said if in_force else None,
                    actor=actor,
                    request_id=request_id,
                    prior_seq=answer.records[-1].seq,
                    reason=BROUGHT_BACK if in_force else None,
                )
        return self._result(answer_id, "Brought back." if in_force else "Taken back.")

    def _record(
        self,
        answer_id: str,
        value: dict[str, Any] | None,
        *,
        actor: str,
        request_id: str,
        prior_seq: int,
        reason: str | None = None,
    ) -> None:
        try:
            self._runs.record_change(
                ChangeRequest(
                    target_kind=OWN_ACCOUNT,
                    target_id=answer_id,
                    value=value,
                    actor=actor,
                    request_id=request_id,
                    prior_seq=prior_seq,
                    reason=reason,
                )
            )
        except (ChangeConflict, ValueError) as exc:
            raise HTTPException(status_code=409, detail=ALREADY_CHANGED) from exc

    def _result(self, answer_id: str, message: str) -> dict[str, Any]:
        updated = self._changes.follow()
        return {
            "answer_id": answer_id,
            "message": message + ("" if updated else " The figures will follow in a moment."),
            "figures_updated": updated,
        }

    def _answer(self, answer_id: str) -> Answer:
        found = next((a for a in read_answers(self._runs) if a.target_id == answer_id), None)
        if found is None:
            raise HTTPException(status_code=404, detail="There is no such answer.")
        return found

    def _number(self, run_id: str, row_number: int) -> str:
        number = number_at(self._service, run_id, row_number)
        if number is None or self._transformation is None:
            raise HTTPException(status_code=409, detail=NO_QUESTION)
        return number

    def _offered(self, number: str, account_id: str | None) -> str | None:
        """Only an open question can be answered, with an account it offers."""
        questions = on_warehouse(
            self._transformation,
            "own_accounts.questions",
            lambda service: open_questions(self._service, service),
            write=False,
        )
        question = next((q for q in questions if q["number"] == number), None)
        if question is None:
            raise HTTPException(status_code=409, detail=NO_QUESTION)
        if account_id is None:
            return None
        if account_id not in {option["account_id"] for option in question["accounts"]}:
            raise HTTPException(status_code=409, detail=NO_QUESTION)
        return account_id
