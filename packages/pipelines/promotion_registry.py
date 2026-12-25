from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Generic, TypeVar, cast

from packages.pipelines.imported_files import (
    FILE_KINDS,
    conflict_message,
    file_outcome,
    is_imported,
    kept_file_bytes,
    load_imported_file,
    read_imported_files,
    repeated_rows,
)
from packages.pipelines.promotion_types import PromotionResult
from packages.pipelines.runs_in_force import ImportTakenBack, taken_back_run_ids
from packages.pipelines.transformation_domain_registry import (
    TransformationCountHandler,
    TransformationDomainHandler,
    TransformationDomainRegistry,
    TransformationLoadHandler,
)
from packages.shared.extensions import ExtensionRegistry
from packages.storage.blob import BlobStore
from packages.storage.control_plane import ContractCatalogStore
from packages.storage.run_metadata import RunMetadataStore

if TYPE_CHECKING:
    from packages.pipelines.transformation_service import TransformationService


TAKEN_BACK_REASON = "this import was taken back"

PromotionRunner = Callable[["PromotionRuntime"], PromotionResult]
ServiceT = TypeVar("ServiceT")
RowT = TypeVar("RowT")


@dataclass(frozen=True)
class PromotionRuntime:
    run_id: str
    landing_root: Path
    metadata_repository: RunMetadataStore
    config_repository: ContractCatalogStore
    transformation_service: TransformationService
    blob_store: BlobStore | None = None
    extension_registry: ExtensionRegistry | None = None


@dataclass(frozen=True)
class PromotionHandler:
    handler_key: str
    default_publications: tuple[str, ...]
    supported_publications: tuple[str, ...]
    runner: PromotionRunner


@dataclass(frozen=True)
class CanonicalPromotionProcessor(Generic[ServiceT, RowT]):
    build_runtime_service: Callable[[PromotionRuntime], ServiceT]
    get_run: Callable[[ServiceT, str], Any]
    get_canonical_rows: Callable[[ServiceT, str], list[RowT]]
    serialize_row: Callable[[RowT], dict[str, Any]]
    count_existing: Callable[["TransformationService", str], int]
    load_rows: Callable[
        ["TransformationService", list[dict[str, Any]], str, str],
        int,
    ]
    required_header: set[str] | None = None
    contract_mismatch_reason: str | None = None
    #: Runs after the rows are in and before the marts are rebuilt.
    before_refresh: Callable[[ServiceT, "TransformationService"], object] | None = None
    #: Set for files whose rows are kept per import and rebuilt.
    file_kind: str | None = None


def build_domain_canonical_promotion_processor(
    *,
    domain_key: str,
    build_runtime_service: Callable[[PromotionRuntime], ServiceT],
    get_run: Callable[[ServiceT, str], Any],
    get_canonical_rows: Callable[[ServiceT, str], list[RowT]],
    serialize_row: Callable[[RowT], dict[str, Any]],
    required_header: set[str] | None = None,
    contract_mismatch_reason: str | None = None,
    before_refresh: Callable[[ServiceT, "TransformationService"], object] | None = None,
    file_kind: str | None = None,
) -> CanonicalPromotionProcessor[ServiceT, RowT]:
    return CanonicalPromotionProcessor(
        build_runtime_service=build_runtime_service,
        get_run=get_run,
        get_canonical_rows=get_canonical_rows,
        serialize_row=serialize_row,
        count_existing=lambda transformation_service, run_id: (
            transformation_service.count_domain_rows(domain_key, run_id=run_id)
        ),
        load_rows=lambda transformation_service, rows, run_id, source_name: (
            transformation_service.load_domain_rows(
                domain_key,
                rows,
                run_id=run_id,
                source_system=source_name,
            )
        ),
        required_header=required_header,
        contract_mismatch_reason=contract_mismatch_reason,
        before_refresh=before_refresh,
        file_kind=file_kind,
    )


def _skipped_result(
    run_id: str,
    *,
    publication_keys: tuple[str, ...],
    skip_reason: str,
    marts_refreshed: list[str] | None = None,
) -> PromotionResult:
    return PromotionResult(
        run_id=run_id,
        facts_loaded=0,
        marts_refreshed=marts_refreshed or [],
        publication_keys=list(publication_keys),
        skipped=True,
        skip_reason=skip_reason,
    )


def run_canonical_promotion(
    run_id: str,
    *,
    service: ServiceT,
    transformation_service: "TransformationService",
    processor: CanonicalPromotionProcessor[ServiceT, RowT],
    publication_keys: tuple[str, ...],
    refresh_publication_keys: tuple[str, ...] = (),
) -> PromotionResult:
    run = processor.get_run(service, run_id)
    if not run.passed:
        return _skipped_result(
            run_id,
            publication_keys=publication_keys,
            skip_reason=(f"run status is {run.status.value!r}; only passed runs are promoted"),
        )
    if processor.required_header and not processor.required_header.issubset(set(run.header)):
        return _skipped_result(
            run_id,
            publication_keys=publication_keys,
            skip_reason=processor.contract_mismatch_reason
            or "run does not match the canonical contract",
        )
    kind = FILE_KINDS.get(processor.file_kind or "")
    if kind is not None:
        # Before loading, so that what an earlier release loaded is known.
        _read_files(service, transformation_service)
    loaded = (
        is_imported(transformation_service.store, run_id)
        if kind is not None
        else processor.count_existing(transformation_service, run_id) > 0
    )
    if loaded:
        if processor.before_refresh is not None:
            processor.before_refresh(service, transformation_service)
        marts_refreshed = transformation_service.refresh_publications(refresh_publication_keys)
        return _skipped_result(
            run_id,
            publication_keys=publication_keys,
            marts_refreshed=marts_refreshed,
            skip_reason="run already promoted",
        )

    row_dicts = [
        processor.serialize_row(row) for row in processor.get_canonical_rows(service, run_id)
    ]
    if kind is not None:
        conflicts, _ = repeated_rows(
            kind, kept_file_bytes(cast(Any, service).blob_store, run)
        )
        if conflicts:
            return _skipped_result(
                run_id,
                publication_keys=publication_keys,
                skip_reason=conflict_message(conflicts),
            )
    try:
        facts_loaded = (
            load_imported_file(
                transformation_service, row_dicts, run=run, kind=kind)
            if kind is not None
            else processor.load_rows(
                transformation_service, row_dicts, run_id, run.source_name
            )
        )
    except ImportTakenBack:
        return PromotionResult(
            run_id=run_id,
            facts_loaded=0,
            marts_refreshed=[],
            skipped=True,
            skip_reason=TAKEN_BACK_REASON,
        )
    if processor.before_refresh is not None:
        processor.before_refresh(service, transformation_service)
    marts_refreshed = transformation_service.refresh_publications(refresh_publication_keys)
    return PromotionResult(
        run_id=run_id,
        facts_loaded=facts_loaded,
        marts_refreshed=marts_refreshed,
        publication_keys=list(publication_keys),
        file_outcome=(
            _outcome(service, transformation_service, run_id) if kind is not None else None
        ),
    )


def _read_files(service: Any, transformation_service: "TransformationService") -> None:
    read_imported_files(
        service.metadata_repository, service.blob_store, transformation_service
    )


def _outcome(
    service: Any, transformation_service: "TransformationService", run_id: str
) -> dict[str, Any] | None:
    return file_outcome(
        cast(Any, transformation_service).store,
        run_id,
        taken_back_run_ids(service.metadata_repository),
        lambda other: service.metadata_repository.get_run(other).file_name,
    )


def build_canonical_promotion_handler(
    *,
    handler_key: str,
    default_publications: tuple[str, ...],
    refresh_publication_keys: tuple[str, ...] = (),
    processor: CanonicalPromotionProcessor[Any, Any],
    supported_publications: tuple[str, ...] | None = None,
) -> PromotionHandler:
    resolved_supported_publications = supported_publications or default_publications

    def run(runtime: PromotionRuntime) -> PromotionResult:
        return run_canonical_promotion(
            runtime.run_id,
            service=processor.build_runtime_service(runtime),
            transformation_service=runtime.transformation_service,
            processor=processor,
            publication_keys=default_publications,
            refresh_publication_keys=refresh_publication_keys,
        )

    return PromotionHandler(
        handler_key=handler_key,
        default_publications=default_publications,
        supported_publications=resolved_supported_publications,
        runner=run,
    )


def register_domain_canonical_promotion_handler(
    *,
    promotion_handler_registry: "PromotionHandlerRegistry",
    transformation_domain_registry: TransformationDomainRegistry,
    handler_key: str,
    domain_key: str,
    default_publications: tuple[str, ...],
    build_runtime_service: Callable[[PromotionRuntime], ServiceT],
    get_run: Callable[[ServiceT, str], Any],
    get_canonical_rows: Callable[[ServiceT, str], list[RowT]],
    serialize_row: Callable[[RowT], dict[str, Any]],
    load_rows: TransformationLoadHandler,
    count_rows: TransformationCountHandler,
    refresh_publication_keys: tuple[str, ...] = (),
    supported_publications: tuple[str, ...] | None = None,
    required_header: set[str] | None = None,
    contract_mismatch_reason: str | None = None,
) -> PromotionHandler:
    """Register a transformation-domain loader and matching canonical handler together."""

    transformation_domain_registry.register(
        TransformationDomainHandler(
            domain_key=domain_key,
            load_rows=load_rows,
            count_rows=count_rows,
        )
    )
    handler = build_canonical_promotion_handler(
        handler_key=handler_key,
        default_publications=default_publications,
        refresh_publication_keys=refresh_publication_keys,
        supported_publications=supported_publications,
        processor=build_domain_canonical_promotion_processor(
            domain_key=domain_key,
            build_runtime_service=build_runtime_service,
            get_run=get_run,
            get_canonical_rows=get_canonical_rows,
            serialize_row=serialize_row,
            required_header=required_header,
            contract_mismatch_reason=contract_mismatch_reason,
        ),
    )
    promotion_handler_registry.register(handler)
    return handler


class PromotionHandlerRegistry:
    def __init__(self) -> None:
        self._handlers: dict[str, PromotionHandler] = {}

    def register(self, handler: PromotionHandler) -> None:
        existing = self._handlers.get(handler.handler_key)
        if existing is not None and existing != handler:
            raise ValueError(f"Promotion handler already registered: {handler.handler_key}")
        self._handlers[handler.handler_key] = handler

    def get(self, handler_key: str) -> PromotionHandler:
        try:
            return self._handlers[handler_key]
        except KeyError as exc:
            raise ValueError(f"Unsupported transformation package handler: {handler_key}") from exc

    def list(self) -> list[PromotionHandler]:
        return [self._handlers[handler_key] for handler_key in sorted(self._handlers)]


def serialize_promotion_handler(handler: PromotionHandler) -> dict[str, object]:
    return {
        "handler_key": handler.handler_key,
        "default_publications": list(handler.default_publications),
        "supported_publications": list(handler.supported_publications),
    }


def serialize_promotion_handler_registry(
    registry: PromotionHandlerRegistry,
) -> list[dict[str, object]]:
    return [
        serialize_promotion_handler(handler)
        for handler in registry.list()
    ]


_DEFAULT_PROMOTION_HANDLER_REGISTRY: PromotionHandlerRegistry | None = None


def get_default_promotion_handler_registry() -> PromotionHandlerRegistry:
    global _DEFAULT_PROMOTION_HANDLER_REGISTRY
    if _DEFAULT_PROMOTION_HANDLER_REGISTRY is None:
        from packages.pipelines.household_promotion_handlers import (
            register_builtin_promotion_handlers,
        )

        registry = PromotionHandlerRegistry()
        register_builtin_promotion_handlers(registry)
        _DEFAULT_PROMOTION_HANDLER_REGISTRY = registry
    return _DEFAULT_PROMOTION_HANDLER_REGISTRY
