from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request

from apps.api.auth_runtime import NOT_SIGNED_IN
from apps.api.models import ImportChangeRequest, OwnAccountAnswerRequest
from apps.api.own_accounts import OwnAccounts
from apps.api.response_models import (
    OwnAccountPreviewModel,
    OwnAccountResultModel,
    OwnAccountsModel,
)
from apps.api.routes.action_proposal_routes import request_actor


def register_own_account_routes(app: FastAPI, own_accounts: OwnAccounts) -> None:
    def actor(request: Request) -> str:
        return request_actor(request).name or NOT_SIGNED_IN

    @app.get("/own-accounts", response_model=OwnAccountsModel)
    async def list_own_accounts() -> dict[str, Any]:
        return own_accounts.overview()

    @app.get(
        "/own-accounts/questions/{run_id}/{row_number}/preview",
        response_model=OwnAccountPreviewModel,
    )
    async def preview_own_account(
        run_id: str, row_number: int, account_id: str
    ) -> dict[str, Any]:
        return own_accounts.preview(run_id, row_number, account_id)

    @app.post(
        "/own-accounts/questions/{run_id}/{row_number}",
        response_model=OwnAccountResultModel,
    )
    async def answer_own_account(
        run_id: str, row_number: int, body: OwnAccountAnswerRequest, request: Request
    ) -> dict[str, Any]:
        return own_accounts.answer(
            run_id,
            row_number,
            own=body.own,
            account_id=body.account_id,
            actor=actor(request),
            request_id=body.request_id or uuid4().hex,
        )

    def change(
        answer_id: str, request: Request, body: ImportChangeRequest | None, *, in_force: bool
    ) -> dict[str, Any]:
        return own_accounts.change(
            answer_id,
            in_force=in_force,
            actor=actor(request),
            request_id=(body and body.request_id) or uuid4().hex,
        )

    @app.post("/own-accounts/{answer_id}/take-back", response_model=OwnAccountResultModel)
    async def take_back_answer(
        answer_id: str, request: Request, body: ImportChangeRequest | None = None
    ) -> dict[str, Any]:
        return change(answer_id, request, body, in_force=False)

    @app.post("/own-accounts/{answer_id}/bring-back", response_model=OwnAccountResultModel)
    async def bring_back_answer(
        answer_id: str, request: Request, body: ImportChangeRequest | None = None
    ) -> dict[str, Any]:
        return change(answer_id, request, body, in_force=True)
