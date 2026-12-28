from __future__ import annotations

from datetime import datetime
from typing import Any, Callable
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from apps.api.auth_runtime import NOT_SIGNED_IN
from apps.api.import_changes import ImportChanges
from apps.api.models import ImportChangeRequest, OverlapAnswerRequest
from apps.api.overlapping_files import OverlappingFiles
from apps.api.response_models import (
    ImportChangePreviewModel,
    ImportChangeResultModel,
    ImportHistoryModel,
    OpenOverlapsModel,
    OverlapModel,
    OverlapResultModel,
    RecountsModel,
    RunMutationResponseModel,
)
from apps.api.routes.action_proposal_routes import request_actor
from apps.api.unfinished_imports import UnfinishedImports
from packages.application.use_cases.run_management import retry_ingest_run
from packages.domains.finance.pipelines.account_transaction_service import AccountTransactionService
from packages.domains.finance.pipelines.budget_service import BudgetService
from packages.domains.finance.pipelines.contract_price_service import ContractPriceService
from packages.domains.finance.pipelines.loan_service import LoanService
from packages.domains.finance.pipelines.op_account_export import is_op_export
from packages.domains.finance.pipelines.subscription_service import SubscriptionService
from packages.pipelines.account_overlap import blocked_reason, own_file_refusal
from packages.pipelines.configured_csv_ingestion import ConfiguredCsvIngestionService
from packages.pipelines.promotion import PromotionResult
from packages.pipelines.promotion_registry import PromotionHandlerRegistry
from packages.pipelines.run_context import RunControlContext, merge_run_context
from packages.pipelines.runs_in_force import taken_back_run_ids
from packages.pipelines.stored_files import read_whole_upload
from packages.pipelines.transformation_service import TransformationService
from packages.shared.extensions import ExtensionRegistry
from packages.storage.control_plane import ConfigCatalogStore
from packages.storage.run_metadata import IngestionRunRecord, IngestionRunStatus


def register_run_routes(
    app: FastAPI,
    *,
    unfinished_imports: UnfinishedImports,
    import_changes: ImportChanges,
    service: AccountTransactionService,
    configured_ingestion_service: ConfiguredCsvIngestionService,
    resolved_config_repository: ConfigCatalogStore,
    transformation_service: TransformationService | None,
    subscription_service: SubscriptionService | None,
    contract_price_service: ContractPriceService | None,
    budget_service: BudgetService,
    loan_service: LoanService,
    registry: ExtensionRegistry,
    promotion_handler_registry: PromotionHandlerRegistry | None,
    load_run_manifest_and_context: Callable[[IngestionRunRecord], tuple[Any, Any]],
    build_run_recovery: Callable[[IngestionRunRecord, Any], dict[str, Any]],
    serialize_run: Callable[..., dict[str, Any]],
    serialize_run_detail: Callable[[IngestionRunRecord], dict[str, Any]],
    build_run_response: Callable[..., JSONResponse],
    publish_reporting: Callable[[PromotionResult | None], None],
    household_timezone: str,
) -> None:
    @app.get("/runs")
    async def list_runs(
        dataset: str | None = None,
        status: str | None = None,
        from_date: datetime | None = None,
        to_date: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        try:
            run_status = IngestionRunStatus(status) if status else None
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status!r}")
        runs = service.metadata_repository.list_runs(
            dataset_name=dataset,
            status=run_status,
            from_date=from_date,
            to_date=to_date,
            limit=limit,
            offset=offset,
        )
        total = service.metadata_repository.count_runs(
            dataset_name=dataset,
            status=run_status,
            from_date=from_date,
            to_date=to_date,
        )
        waiting = unfinished_imports.awaiting(runs)
        taken_back = taken_back_run_ids(service.metadata_repository)
        return {
            "runs": [
                {
                    **serialize_run(run),
                    "awaiting_reports": run.run_id in waiting,
                    "taken_back": run.run_id in taken_back,
                }
                for run in runs
            ],
            "pagination": {"total": total, "limit": limit, "offset": offset},
        }

    # Before /runs/{run_id}, which would take "changes" for an id.
    @app.get("/runs/changes", response_model=ImportHistoryModel)
    async def list_import_changes() -> dict[str, Any]:
        return {**import_changes.history(), "timezone": household_timezone}

    @app.post("/runs/{run_id}/take-back", response_model=ImportChangeResultModel)
    async def take_back_import(
        run_id: str, request: Request, body: ImportChangeRequest | None = None
    ) -> dict[str, Any]:
        return _change(run_id, request, body, in_force=False)

    @app.post("/runs/{run_id}/bring-back", response_model=ImportChangeResultModel)
    async def bring_back_import(
        run_id: str, request: Request, body: ImportChangeRequest | None = None
    ) -> dict[str, Any]:
        return _change(run_id, request, body, in_force=True)

    def _change(
        run_id: str, request: Request, body: ImportChangeRequest | None, *, in_force: bool
    ) -> dict[str, Any]:
        body = body or ImportChangeRequest()
        return import_changes.change(
            run_id,
            in_force=in_force,
            actor=request_actor(request).name or NOT_SIGNED_IN,
            request_id=body.request_id or uuid4().hex,
            reason=body.reason,
        )

    @app.get("/runs/{run_id}/take-back", response_model=ImportChangePreviewModel)
    async def preview_take_back(run_id: str) -> dict[str, Any]:
        return import_changes.preview(run_id, in_force=False)

    @app.get("/runs/{run_id}/bring-back", response_model=ImportChangePreviewModel)
    async def preview_bring_back(run_id: str) -> dict[str, Any]:
        return import_changes.preview(run_id, in_force=True)

    def land_again(
        original_run: IngestionRunRecord,
        retry_kind: str,
        source_bytes: bytes,
        retry_context: RunControlContext,
        account_id: str | None = None,
    ) -> tuple[IngestionRunRecord, PromotionResult | None]:
        # Source asset validation for configured_csv stays in the route (raises HTTPException).
        source_asset = None
        if retry_kind == "configured_csv":
            if (
                retry_context.source_system_id is None
                or retry_context.dataset_contract_id is None
                or retry_context.column_mapping_id is None
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Configured retry is missing required binding context.",
                )
            if retry_context.source_asset_id is not None:
                source_asset = resolved_config_repository.get_source_asset(retry_context.source_asset_id)
                if source_asset.archived:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Source asset is archived: {source_asset.source_asset_id}",
                    )
                if not source_asset.enabled:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Source asset is disabled: {source_asset.source_asset_id}",
                    )

        return retry_ingest_run(
            original_run,
            retry_kind,
            source_bytes,
            retry_context,
            service=service,
            configured_ingestion_service=configured_ingestion_service,
            subscription_service=subscription_service,
            contract_price_service=contract_price_service,
            budget_service=budget_service,
            loan_service=loan_service,
            config_repository=resolved_config_repository,
            source_asset=source_asset,
            transformation_service=transformation_service,
            registry=registry,
            promotion_handler_registry=promotion_handler_registry,
            publish_reporting=publish_reporting,
            account_id=account_id,
        )

    def land_held_file(run: IngestionRunRecord, account_id: str | None) -> IngestionRunRecord:
        """Import a file that waited for answers; it is an import of its own."""
        _, context = load_run_manifest_and_context(run)
        recovery = build_run_recovery(run, context)
        if not recovery["retry_supported"]:
            raise HTTPException(
                status_code=400,
                detail=str(recovery["reason"] or "Upload the file again."),
            )
        landed, _ = land_again(
            run,
            recovery["retry_kind"],
            read_whole_upload(run, service.blob_store),
            context or RunControlContext(),
            account_id,
        )
        return landed

    overlapping_files = OverlappingFiles(
        service=service, changes=import_changes, land_again=land_held_file
    )

    @app.get("/runs/overlaps", response_model=OpenOverlapsModel)
    async def list_open_overlaps() -> dict[str, Any]:
        return {"files": overlapping_files.open(), "waiting": overlapping_files.waiting()}

    @app.get("/runs/recounts", response_model=RecountsModel)
    async def list_recounts() -> dict[str, Any]:
        """What an update counts differently, until somebody has seen it."""
        return {"recounts": import_changes.recounts()}

    @app.post("/runs/recounts/{recount_id}/seen", status_code=204)
    async def mark_recount_seen(recount_id: str, request: Request) -> None:
        import_changes.recount_seen(recount_id, request_actor(request).name or NOT_SIGNED_IN)

    @app.get("/runs/{run_id}/overlap", response_model=OverlapModel)
    async def show_overlap(run_id: str) -> dict[str, Any]:
        return overlapping_files.show(run_id)

    @app.post("/runs/{run_id}/overlap", response_model=OverlapResultModel)
    async def answer_overlap(
        run_id: str, body: OverlapAnswerRequest, request: Request
    ) -> dict[str, Any]:
        actor = request_actor(request).name or NOT_SIGNED_IN
        request_id = body.request_id or uuid4().hex
        if body.leave_out:
            return overlapping_files.leave_out(run_id, actor=actor, request_id=request_id)
        if body.take_back:
            return overlapping_files.take_back(
                run_id, body.take_back, actor=actor, request_id=request_id
            )
        return overlapping_files.answer(
            run_id,
            {answer.row: answer.same_as for answer in body.answers},
            actor=actor,
            request_id=request_id,
        )

    @app.get("/runs/{run_id}")
    async def get_run(run_id: str) -> dict[str, Any]:
        run = service.get_run(run_id)
        return {
            # The household clock, to show the run's times on.
            "timezone": household_timezone,
            "run": {
                **serialize_run_detail(run),
                "awaiting_reports": run.run_id in unfinished_imports.awaiting([run]),
                **import_changes.describe(run),
                "blocked_by_run_id": import_changes.blocked_by(run),
                "file_outcome": import_changes.outcome(run),
                "blocked_reason": blocked_reason(run),
                "file_unreadable": import_changes.file_unreadable(run),
            }
        }

    @app.post("/runs/{run_id}/retry", response_model=RunMutationResponseModel)
    async def retry_run(run_id: str) -> JSONResponse:
        original_run = service.metadata_repository.get_run(run_id)
        if original_run.run_id in taken_back_run_ids(service.metadata_repository):
            raise HTTPException(
                status_code=409,
                detail="This import was taken back. Bring it back instead of running it again.",
            )
        if original_run.passed and import_changes.file_unreadable(original_run):
            raise HTTPException(
                status_code=409,
                detail=own_file_refusal(original_run, "it can't be imported again"),
            )
        if unfinished_imports.awaiting([original_run]):
            # Finish this run; landing the file again would leave it behind.
            return build_run_response(
                original_run, promotion=unfinished_imports.finish(original_run)
            )
        _, context = load_run_manifest_and_context(original_run)
        recovery = build_run_recovery(original_run, context)
        if not recovery["retry_supported"]:
            raise HTTPException(
                status_code=400,
                detail=str(recovery["reason"] or "Run retry is not supported."),
            )
        try:
            source_bytes = read_whole_upload(original_run, service.blob_store)
        except (KeyError, OSError, ValueError) as exc:
            raise HTTPException(
                status_code=409,
                detail=own_file_refusal(original_run, "it can't be imported again", exc),
            ) from exc

        retry_context = merge_run_context(context, retry_of_run_id=original_run.run_id)
        assert retry_context is not None  # retry_of_run_id is always populated
        retry_kind = recovery["retry_kind"]

        if retry_kind == "account_transactions" and is_op_export(source_bytes):
            # The file names no account, so it cannot be landed from here.
            raise HTTPException(
                status_code=400,
                detail="To run this import again, upload the file and name the account.",
            )

        retried_run, promotion = land_again(original_run, retry_kind, source_bytes, retry_context)
        return build_run_response(retried_run, promotion=promotion)
