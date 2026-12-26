from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from ipaddress import ip_network
from pathlib import Path
from typing import Any, Union

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from apps.agent.mcp_server import MCP_PROTOCOL_VERSION, SERVER_NAME, SERVER_VERSION
from apps.api.auth_policies import API_ROUTE_AUTHORIZATION_LOOKUP
from apps.api.auth_runtime import (
    build_auth_context,
    build_auth_event_recorder,
    build_lockout_checker,
    cookie_secure_for_request,
    register_auth_middleware,
)
from apps.api.import_changes import ImportChanges
from apps.api.ops_metrics import install_http_metrics, render_metrics_response
from apps.api.own_accounts import OwnAccounts
from apps.api.routes.action_proposal_routes import register_action_proposal_routes
from apps.api.routes.adapter_routes import register_adapter_routes
from apps.api.routes.agent_routes import (
    build_agent_publication_index,
    publication_display_names,
    register_agent_routes,
)
from apps.api.routes.almanac_routes import register_almanac_routes
from apps.api.routes.assistant_routes import register_assistant_routes
from apps.api.routes.attention_record_routes import register_attention_record_routes
from apps.api.routes.auth_routes import register_auth_routes
from apps.api.routes.briefing_routes import register_briefing_routes
from apps.api.routes.category_routes import register_category_routes
from apps.api.routes.config_routes import register_config_routes
from apps.api.routes.contract_routes import register_contract_routes
from apps.api.routes.control_routes import register_control_routes
from apps.api.routes.control_terminal_routes import register_control_terminal_routes
from apps.api.routes.decision_routes import register_decision_routes
from apps.api.routes.ha_routes import register_ha_routes
from apps.api.routes.homelab_routes import register_homelab_routes
from apps.api.routes.ingest_routes import register_ingest_routes
from apps.api.routes.lineage_routes import register_lineage_routes
from apps.api.routes.own_account_routes import register_own_account_routes
from apps.api.routes.pack_routes import register_pack_routes
from apps.api.routes.policy_routes import register_policy_routes
from apps.api.routes.report_routes import register_report_routes
from apps.api.routes.run_routes import register_run_routes
from apps.api.routes.scenario_routes import register_scenario_routes
from apps.api.routes.wallboard_routes import register_wallboard_routes
from apps.api.runtime_state import (
    build_operational_summary as build_runtime_operational_summary,
)
from apps.api.runtime_state import (
    update_auth_runtime_metrics,
    update_worker_runtime_metrics,
)
from apps.api.support import (
    build_column_mapping_diff,
    build_dataset_contract_diff,
    build_run_remediation,
    build_run_response,
    request_principal_from_user,
    require_upload,
    resolve_configured_ingest_binding,
    serialize_promotion,
    serialize_run,
    to_jsonable,
)
from apps.api.unfinished_imports import UnfinishedImports
from apps.api.warehouse_access import install_warehouse_access
from packages.adapters.contracts import AdapterPack, TrustLevel
from packages.adapters.export_renderer import EXPORT_RENDERER_MANIFEST
from packages.adapters.ha_adapters import (
    HA_ADAPTER_PACK,
    HaActionAdapter,
    HaIngestAdapter,
    HaMqttPublishAdapter,
)
from packages.adapters.instance_registry import AdapterInstanceRegistry
from packages.adapters.prometheus_adapter import (
    PROMETHEUS_ADAPTER_PACK,
    PROMETHEUS_INGEST_MANIFEST,
    PrometheusIngestAdapter,
)
from packages.adapters.registry import AdapterRegistry
from packages.application.use_cases.agent_capability_manifest import (
    build_agent_capability_manifest,
)
from packages.application.use_cases.ops_metrics import (
    OpsMetricsCollector,
    build_ops_metrics_collector,
)
from packages.application.use_cases.run_management import (
    build_run_detail,
)
from packages.application.use_cases.run_management import (
    load_run_manifest_and_context as _uc_load_run_manifest_and_context,
)
from packages.application.use_cases.run_recovery import build_run_recovery
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
    UploadRefused,
)
from packages.domains.finance.pipelines.budget_service import BudgetService
from packages.domains.finance.pipelines.contract_price_service import ContractPriceService
from packages.domains.finance.pipelines.loan_service import LoanService
from packages.domains.finance.pipelines.subscription_service import SubscriptionService
from packages.pipelines.almanac_reporting import catch_up_almanac
from packages.pipelines.composition.builtin_packs import BUILTIN_CAPABILITY_PACKS
from packages.pipelines.configured_csv_ingestion import ConfiguredCsvIngestionService
from packages.pipelines.promotion import (
    PromotionResult,
)
from packages.pipelines.promotion_registry import (
    PromotionHandlerRegistry,
    get_default_promotion_handler_registry,
)
from packages.pipelines.reporting_currency import StaleReportingSchemaError
from packages.pipelines.reporting_service import (
    PublicationMissingError,
    PublicationNotPublishedError,
    ReportingService,
    publish_promotion_reporting,
)
from packages.pipelines.run_context import RunControlContext
from packages.pipelines.runs_in_force import find_run_in_force
from packages.platform.action_proposals import ActionProposalRegistry as ApprovalActionRegistry
from packages.platform.action_proposals import build_action_proposal_registry
from packages.platform.auth.break_glass import BreakGlassController
from packages.platform.auth.machine_jwt_provider import MachineJwtProvider
from packages.platform.auth.middleware_metrics import (
    INGESTION_DURATION_HELP,
    INGESTION_DURATION_METRIC,
)
from packages.platform.auth.oidc_provider import OidcProvider
from packages.platform.auth.proxy_provider import ProxyProvider
from packages.platform.auth.route_policy_engine import RouteAuthorizationLookup
from packages.platform.auth.session_manager import SessionManager
from packages.platform.publication_confidence import (
    PublicationConfidenceSnapshot,
    get_latest_publication_confidence,
)
from packages.platform.publication_keys import PublicationKeyResolver
from packages.platform.runtime.container import AppContainer
from packages.shared.auth_modes import (
    normalize_auth_mode,
    normalize_identity_mode,
)
from packages.shared.extensions import (
    ExtensionRegistry,
    build_builtin_extension_registry,
)
from packages.shared.function_registry import FunctionRegistry
from packages.shared.household_time import household_zone
from packages.shared.metrics import metrics_registry
from packages.shared.pack_catalog import current_platform_version
from packages.shared.settings import AppSettings
from packages.storage.auth_store import AuthStore
from packages.storage.control_plane import ControlPlaneStore
from packages.storage.ingestion_config import IngestionConfigRepository
from packages.storage.run_metadata import IngestionRunRecord


def _initialize_metrics() -> None:
    """Pre-declare all Prometheus counters/gauges so /metrics renders at cold start."""
    metrics_registry.inc("ingestion_runs_total", 0, help_text="Total ingestion runs observed by the API.")
    metrics_registry.inc("ingestion_failures_total", 0, help_text="Total failed or rejected ingestion runs observed by the API.")
    metrics_registry.inc(INGESTION_DURATION_METRIC, 0, help_text=INGESTION_DURATION_HELP)
    metrics_registry.set("worker_queue_depth", 0, help_text="Current queued schedule-dispatch count.")
    metrics_registry.set("worker_running_dispatches", 0, help_text="Current running schedule-dispatch count.")
    metrics_registry.set("worker_failed_dispatches", 0, help_text="Current failed schedule-dispatch count.")
    metrics_registry.set("worker_stale_dispatches", 0, help_text="Current running schedule-dispatch count with expired claims.")
    metrics_registry.set("worker_recovered_dispatches", 0, help_text="Current recovered schedule-dispatch count in control-plane history.")
    metrics_registry.set("worker_active_workers", 0, help_text="Current worker heartbeat count.")
    metrics_registry.set("worker_oldest_heartbeat_age_seconds", 0, help_text="Age in seconds of the oldest recorded worker heartbeat.")
    metrics_registry.set("worker_failed_dispatch_ratio", 0, help_text="Failed dispatches divided by total terminal dispatches.")
    metrics_registry.inc("auth_failures_total", 0, help_text="Total failed login attempts observed by the API.")
    metrics_registry.inc("auth_lockouts_total", 0, help_text="Total login lockouts observed by the API.")
    metrics_registry.inc(
        "auth_legacy_mode_fallback_startups_total",
        0,
        help_text=(
            "Total startup validations that relied on legacy "
            "HOMELAB_ANALYTICS_AUTH_MODE fallback instead of explicit "
            "HOMELAB_ANALYTICS_IDENTITY_MODE."
        ),
    )
    metrics_registry.inc(
        "auth_machine_jwt_authenticated_requests_total",
        0,
        help_text=(
            "Total successfully authenticated machine-JWT bearer requests "
            "observed by this API process."
        ),
    )
    metrics_registry.inc(
        "auth_machine_jwt_failed_requests_total",
        0,
        help_text=(
            "Total rejected machine-JWT bearer requests observed by this API process."
        ),
    )


def ensure_matching_identifier(
    resource_name: str,
    path_value: str,
    body_value: str,
) -> None:
    """Raise 400 if a request body identifier does not match its URL path segment."""
    if path_value != body_value:
        raise HTTPException(
            status_code=400,
            detail=f"{resource_name} in the request body must match the path.",
        )


def _load_run_manifest_and_context(
    run: IngestionRunRecord,
    *,
    blob_store: Any,
    logger: logging.Logger,
) -> tuple[dict[str, Any] | None, RunControlContext | None]:
    return _uc_load_run_manifest_and_context(run, blob_store=blob_store, logger=logger)


def _build_run_recovery_payload(
    run: IngestionRunRecord,
    context: RunControlContext | None,
    *,
    has_subscription_service: bool,
    has_contract_price_service: bool,
) -> dict[str, Any]:
    return build_run_recovery(
        run,
        context,
        has_subscription_service=has_subscription_service,
        has_contract_price_service=has_contract_price_service,
    )


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(FileNotFoundError)
    async def handle_missing_file(_, exc: FileNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"error": str(exc)})

    @app.exception_handler(KeyError)
    async def handle_missing_key(_, exc: KeyError) -> JSONResponse:
        message = exc.args[0] if exc.args else str(exc)
        return JSONResponse(status_code=404, content={"error": message})

    @app.exception_handler(PublicationNotPublishedError)
    async def handle_not_published(_, exc: PublicationNotPublishedError) -> JSONResponse:
        missing = isinstance(exc, PublicationMissingError)
        return JSONResponse(
            status_code=503 if missing else 404,
            content={
                "error": exc.args[0],
                "code": "publication_missing" if missing else "publication_not_published",
                "publication": exc.publication,
            },
        )

    @app.exception_handler(UploadRefused)
    async def handle_upload_refused(_, exc: UploadRefused) -> JSONResponse:
        # "detail" tells the web app that nothing was saved.
        content = {"detail": str(exc)}
        if exc.blocked_by_run_id is not None:
            content["blocked_by_run_id"] = exc.blocked_by_run_id
        if exc.reason is not None:
            content["blocked_reason"] = exc.reason
        return JSONResponse(status_code=400, content=content)

    @app.exception_handler(ValueError)
    async def handle_value_error(_, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"error": str(exc)})

    @app.exception_handler(StaleReportingSchemaError)
    async def handle_stale_reporting_schema(
        _, exc: StaleReportingSchemaError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"error": str(exc), "relation": exc.relation_name},
        )


def _register_base_routes(
    app: FastAPI,
    *,
    identity_mode: str,
    break_glass_controller: BreakGlassController | None,
    config_repository: ControlPlaneStore,
    control_plane_backend: str = "sqlite",
    reporting_backend: str = "duckdb",
    metrics_token: str | None = None,
    ops_collector: OpsMetricsCollector | None = None,
) -> None:
    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    async def ready() -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": "ready",
            "identity_mode": identity_mode,
            "control_plane_backend": control_plane_backend,
            "reporting_backend": reporting_backend,
        }
        if break_glass_controller is not None:
            status = break_glass_controller.status()
            payload["break_glass"] = {
                "enabled": status.enabled,
                "internal_only": status.internal_only,
                "ttl_minutes": status.ttl_minutes,
                "allowed_cidrs": list(status.allowed_cidrs),
                "active": status.active,
                "active_until": status.active_until,
            }
        return payload

    @app.get("/metrics")
    async def metrics(request: Request) -> PlainTextResponse:
        return render_metrics_response(
            request,
            registry=metrics_registry,
            metrics_token=metrics_token,
            refreshers=(
                lambda: update_worker_runtime_metrics(config_repository),
                lambda: update_auth_runtime_metrics(config_repository),
            ),
            ops_collector=ops_collector,
        )


def _build_default_adapter_registry() -> AdapterRegistry:
    """Build and pre-populate the adapter registry with built-in packs.

    Returns
    -------
    AdapterRegistry
        Registry with HA_ADAPTER_PACK, export_core, and prometheus_core packs registered and active.
    """
    registry = AdapterRegistry()

    # Register HA core adapter pack
    registry.register(HA_ADAPTER_PACK)
    registry.activate("ha_core")

    # Register export core pack
    export_pack = AdapterPack(
        pack_key="export_core",
        display_name="Export Core",
        version="1.0",
        trust_level=TrustLevel.VERIFIED,
        adapters=(),
        renderers=(EXPORT_RENDERER_MANIFEST,),
        description="Platform-shipped export renderer pack for CSV/JSON output.",
    )
    registry.register(export_pack)
    registry.activate("export_core")

    # Register Prometheus core pack
    registry.register(PROMETHEUS_ADAPTER_PACK)
    registry.activate("prometheus_core")

    return registry


def _build_container_from_legacy_args(
    service: AccountTransactionService,
    *,
    extension_registry: ExtensionRegistry | None,
    config_repository: ControlPlaneStore | None,
    function_registry: FunctionRegistry | None,
    promotion_handler_registry: PromotionHandlerRegistry | None,
) -> AppContainer:
    """Build a minimal AppContainer from the old-style create_app() positional/keyword args.

    Used for test compatibility — tests that call create_app() with the legacy
    AccountTransactionService + keyword args signature will continue to work
    without changes.
    """
    from packages.pipelines.configured_ingestion_definition import (
        ConfiguredIngestionDefinitionService,
    )
    from packages.pipelines.extension_registries import load_pipeline_registries

    resolved_config_repository = config_repository or IngestionConfigRepository(
        service.landing_root.parent / "config.db"
    )
    resolved_extension_registry = extension_registry or build_builtin_extension_registry()
    resolved_function_registry = function_registry or FunctionRegistry()
    resolved_promotion_handler_registry = (
        promotion_handler_registry or get_default_promotion_handler_registry()
    )
    resolved_configured_definition_service = ConfiguredIngestionDefinitionService(
        landing_root=service.landing_root,
        metadata_repository=service.metadata_repository,
        config_repository=resolved_config_repository,
        blob_store=service.blob_store,
        function_registry=resolved_function_registry,
    )
    # Minimal registries for legacy call paths (no extension loading from paths)
    pipeline_registries = load_pipeline_registries()
    data_dir = service.landing_root.parent
    settings = AppSettings(
        data_dir=data_dir,
        landing_root=service.landing_root,
        metadata_database_path=data_dir / "metadata" / "runs.db",
        account_transactions_inbox_dir=data_dir / "inbox",
        processed_files_dir=data_dir / "processed",
        failed_files_dir=data_dir / "failed",
        api_host="localhost",
        api_port=8080,
        web_host="localhost",
        web_port=8081,
        worker_poll_interval_seconds=60,
    )
    return AppContainer(
        settings=settings,
        blob_store=service.blob_store,
        control_plane_store=resolved_config_repository,
        run_metadata_store=service.metadata_repository,
        extension_registry=resolved_extension_registry,
        function_registry=resolved_function_registry,
        promotion_handler_registry=resolved_promotion_handler_registry,
        transformation_domain_registry=pipeline_registries.transformation_domain_registry,
        publication_refresh_registry=pipeline_registries.publication_refresh_registry,
        pipeline_catalog_registry=pipeline_registries.pipeline_catalog_registry,
        configured_definition_service=resolved_configured_definition_service,
        capability_packs=BUILTIN_CAPABILITY_PACKS,
    )



def _agent_capability_manifest(settings: AppSettings) -> dict[str, Any] | None:
    """The vuoro-aligned manifest when enabled in settings, else ``None``."""
    if not settings.agent_manifest_enabled:
        return None
    return build_agent_capability_manifest(
        repo_id=settings.agent_manifest_repo_id,
        authority_repo_uuid=settings.agent_authority_repo_uuid,
        server_name=SERVER_NAME,
        server_version=SERVER_VERSION,
        mcp_protocol_version=MCP_PROTOCOL_VERSION,
    )

def create_app(
    service_or_container: Union[AppContainer, AccountTransactionService],
    account_transaction_service: AccountTransactionService | None = None,
    extension_registry: ExtensionRegistry | None = None,
    config_repository: ControlPlaneStore | None = None,
    external_registry_cache_root: Path | None = None,
    function_registry: FunctionRegistry | None = None,
    transformation_service=None,
    reporting_service: ReportingService | None = None,
    promotion_handler_registry: PromotionHandlerRegistry | None = None,
    subscription_service: SubscriptionService | None = None,
    contract_price_service: ContractPriceService | None = None,
    auth_store: AuthStore | None = None,
    auth_mode: str = "disabled",
    identity_mode: str | None = None,
    session_manager: SessionManager | None = None,
    oidc_provider: OidcProvider | None = None,
    machine_jwt_provider: MachineJwtProvider | None = None,
    proxy_provider: ProxyProvider | None = None,
    auth_failure_window_seconds: int = 900,
    auth_failure_threshold: int = 5,
    auth_lockout_seconds: int = 900,
    route_authorization_lookup: RouteAuthorizationLookup | None = None,
    enable_unsafe_admin: bool = False,
    ha_bridge: Any = None,
    ha_mqtt_publisher: Any = None,
    ha_policy_evaluator: Any = None,
    ha_action_dispatcher: Any = None,
    ha_action_proposal_registry: ApprovalActionRegistry | None = None,
    prom_federation_worker: Any = None,
    household_timezone: str | None = None,
) -> FastAPI:
    # Support both the new AppContainer-first call and the legacy
    # AccountTransactionService-first call from existing tests.
    resolved_subscription_service: SubscriptionService | None
    resolved_contract_price_service: ContractPriceService | None
    if isinstance(service_or_container, AppContainer):
        container = service_or_container
        resolved_service = account_transaction_service or AccountTransactionService(
            landing_root=container.settings.landing_root,
            metadata_repository=container.run_metadata_store,
            blob_store=container.blob_store,
        )
        resolved_subscription_service = subscription_service or SubscriptionService(
            landing_root=container.settings.landing_root,
            metadata_repository=container.run_metadata_store,
            blob_store=container.blob_store,
        )
        resolved_contract_price_service = contract_price_service or ContractPriceService(
            landing_root=container.settings.landing_root,
            metadata_repository=container.run_metadata_store,
            blob_store=container.blob_store,
        )
        resolved_identity_mode = container.settings.resolved_identity_mode
        resolved_auth_mode = container.settings.resolved_auth_mode
    else:
        if identity_mode is None and auth_mode.strip().lower() != "disabled":
            raise ValueError(
                "Legacy auth_mode-only create_app calls are no longer supported; "
                "pass identity_mode explicitly."
            )
        resolved_service = service_or_container
        container = _build_container_from_legacy_args(
            resolved_service,
            extension_registry=extension_registry,
            config_repository=config_repository,
            function_registry=function_registry,
            promotion_handler_registry=promotion_handler_registry,
        )
        # Preserve None to keep the old behaviour of returning 404 when these
        # services were not explicitly configured in legacy create_app calls.
        resolved_subscription_service = subscription_service
        resolved_contract_price_service = contract_price_service
        resolved_identity_mode = normalize_identity_mode(identity_mode or "disabled")
        resolved_auth_mode = normalize_auth_mode(resolved_identity_mode)

    budget_service = BudgetService(
        landing_root=resolved_service.landing_root,
        metadata_repository=resolved_service.metadata_repository,
        blob_store=resolved_service.blob_store,
    )
    loan_service = LoanService(
        landing_root=resolved_service.landing_root,
        metadata_repository=resolved_service.metadata_repository,
        blob_store=resolved_service.blob_store,
    )

    # Auto-build a reporting service from transformation_service when reporting_service
    # was not explicitly provided — preserves the behaviour of the original create_app().
    if reporting_service is None and transformation_service is not None:
        reporting_service = ReportingService(
            transformation_service,
            extension_registry=container.extension_registry,
            control_plane_store=container.control_plane_store,
        )

    resolved_config_repository = container.control_plane_store
    # IANA zone for hour-of-day and date reporting; validated by AppSettings,
    # and again here for an explicit override.
    resolved_household_timezone = household_zone(
        household_timezone or container.settings.household_timezone
    ).key
    resolved_external_registry_cache_root = external_registry_cache_root or (
        container.settings.landing_root.parent / "external-registry-cache"
    )

    auth_ctx = build_auth_context(
        resolved_auth_mode=resolved_auth_mode,
        resolved_identity_mode=resolved_identity_mode,
        session_manager=session_manager,
        oidc_provider=oidc_provider,
        proxy_provider=proxy_provider,
        auth_store_candidate=auth_store or resolved_config_repository,
        app_settings=(
            container.settings if isinstance(service_or_container, AppContainer) else None
        ),
    )
    resolved_auth_store = auth_ctx.resolved_auth_store
    break_glass_controller = auth_ctx.break_glass_controller

    configured_ingestion_service = ConfiguredCsvIngestionService(
        landing_root=container.settings.landing_root,
        metadata_repository=resolved_service.metadata_repository,
        config_repository=resolved_config_repository,
        blob_store=container.blob_store,
        function_registry=container.function_registry,
    )

    @asynccontextmanager
    async def _lifespan(_app: FastAPI):
        if ha_bridge is not None:
            ha_bridge.start()
        if ha_mqtt_publisher is not None:
            ha_mqtt_publisher.start()
        import_changes.start()
        if transformation_service is not None:
            try:
                catch_up_almanac(transformation_service, reporting_service)
            except Exception:  # Never keeps the app from starting.
                logger.warning("calendar not filled yet", exc_info=True)
        yield
        import_changes.stop()
        if ha_bridge is not None:
            await ha_bridge.stop()
        if ha_mqtt_publisher is not None:
            await ha_mqtt_publisher.stop()

    app = FastAPI(title="Homelab Analytics API", lifespan=_lifespan)
    app.state.control_plane_store = container.control_plane_store
    app.state.trusted_forwarder_networks = tuple(
        ip_network(cidr.strip(), strict=False)
        for cidr in container.settings.proxy_trusted_cidrs
        if cidr.strip()
    )
    logger = logging.getLogger("homelab_analytics.api")
    record_auth_event = build_auth_event_recorder(resolved_config_repository)
    locked_out_until = build_lockout_checker(
        resolved_config_repository,
        auth_failure_window_seconds=auth_failure_window_seconds,
        auth_failure_threshold=auth_failure_threshold,
        auth_lockout_seconds=auth_lockout_seconds,
    )

    _initialize_metrics()

    def require_unsafe_admin() -> None:
        if resolved_auth_mode != "disabled":
            return
        if not enable_unsafe_admin:
            raise HTTPException(
                status_code=404,
                detail="Unsafe admin routes are disabled until authentication is implemented.",
            )

    def publish_reporting(promotion: PromotionResult | None) -> None:
        publish_promotion_reporting(reporting_service, promotion)

    def load_run_manifest_and_context(
        run: IngestionRunRecord,
    ) -> tuple[dict[str, Any] | None, RunControlContext | None]:
        return _load_run_manifest_and_context(run, blob_store=container.blob_store, logger=logger)

    def serialize_run_detail(run: IngestionRunRecord) -> dict[str, Any]:
        return build_run_detail(
            run,
            blob_store=container.blob_store,
            has_subscription_service=resolved_subscription_service is not None,
            has_contract_price_service=resolved_contract_price_service is not None,
            serialize_run_fn=serialize_run,
            build_run_remediation_fn=build_run_remediation,
            logger=logger,
        )

    register_auth_middleware(
        app,
        logger=logger,
        resolved_auth_mode=resolved_auth_mode,
        resolved_identity_mode=resolved_identity_mode,
        resolved_auth_store=resolved_auth_store,
        resolved_session_manager=session_manager,
        resolved_oidc_provider=oidc_provider,
        resolved_machine_jwt_provider=machine_jwt_provider,
        resolved_proxy_provider=proxy_provider,
        enable_unsafe_admin=enable_unsafe_admin,
        break_glass_controller=break_glass_controller,
        record_auth_event=record_auth_event,
        route_authorization_lookup=(
            API_ROUTE_AUTHORIZATION_LOOKUP
            if route_authorization_lookup is None
            else route_authorization_lookup
        ),
    )
    _register_exception_handlers(app)
    _register_base_routes(
        app,
        identity_mode=resolved_identity_mode,
        break_glass_controller=break_glass_controller,
        config_repository=resolved_config_repository,
        control_plane_backend=container.settings.resolved_control_plane_backend,
        reporting_backend=container.settings.reporting_backend,
        metrics_token=container.settings.metrics_token,
        ops_collector=build_ops_metrics_collector(
            metrics_registry,
            config_repository=resolved_config_repository,
            metadata_repository=container.run_metadata_store,
            backup_dir=container.settings.resolved_backup_dir,
            ha_bridge=ha_bridge,
        ),
    )
    install_warehouse_access(app, transformation_service)
    install_http_metrics(app, metrics_registry)

    register_auth_routes(
        app,
        resolved_auth_mode=resolved_auth_mode,
        resolved_identity_mode=resolved_identity_mode,
        resolved_auth_store=resolved_auth_store,
        resolved_config_repository=resolved_config_repository,
        resolved_session_manager=session_manager,
        resolved_oidc_provider=oidc_provider,
        require_unsafe_admin=require_unsafe_admin,
        cookie_secure_for_request=cookie_secure_for_request,
        break_glass_controller=break_glass_controller,
        record_auth_event=record_auth_event,
        locked_out_until=locked_out_until,
        request_principal_from_user=request_principal_from_user,
        to_jsonable=to_jsonable,
    )

    unfinished_imports = UnfinishedImports(
        metadata_repository=resolved_service.metadata_repository,
        config_repository=resolved_config_repository,
        load_context=load_run_manifest_and_context,
        recovery=lambda run, context: _build_run_recovery_payload(
            run,
            context,
            has_subscription_service=resolved_subscription_service is not None,
            has_contract_price_service=resolved_contract_price_service is not None,
        ),
        service=resolved_service,
        configured_ingestion_service=configured_ingestion_service,
        subscription_service=resolved_subscription_service,
        contract_price_service=resolved_contract_price_service,
        budget_service=budget_service,
        loan_service=loan_service,
        transformation_service=transformation_service,
        registry=container.extension_registry,
        promotion_handler_registry=container.promotion_handler_registry,
        publish_reporting=publish_reporting,
    )

    import_changes = ImportChanges(
        service=resolved_service,
        transformation_service=transformation_service,
        reporting_service=reporting_service,
        unfinished_imports=unfinished_imports,
        household_timezone=household_zone(resolved_household_timezone),
    )

    def respond_finishing_saved(run, *, promotion=None):
        # A repeat of a file that was saved but never imported finishes it.
        if any(issue.code == "duplicate_file" for issue in run.issues):
            original = find_run_in_force(
                resolved_service.metadata_repository, run.sha256, run.dataset_name
            )
            if original is not None and original.run_id in unfinished_imports.awaiting(
                [original]
            ):
                promotion = unfinished_imports.finish(original)
                return build_run_response(original, promotion=promotion)
        return build_run_response(
            run, promotion=promotion, blocked_by_run_id=import_changes.blocked_by(run)
        )

    register_own_account_routes(
        app,
        OwnAccounts(
            service=resolved_service,
            transformation_service=transformation_service,
            changes=import_changes,
        ),
    )
    register_run_routes(
        app,
        unfinished_imports=unfinished_imports,
        import_changes=import_changes,
        service=resolved_service,
        configured_ingestion_service=configured_ingestion_service,
        resolved_config_repository=resolved_config_repository,
        transformation_service=transformation_service,
        subscription_service=resolved_subscription_service,
        contract_price_service=resolved_contract_price_service,
        budget_service=budget_service,
        loan_service=loan_service,
        registry=container.extension_registry,
        promotion_handler_registry=container.promotion_handler_registry,
        load_run_manifest_and_context=load_run_manifest_and_context,
        build_run_recovery=lambda run, context: _build_run_recovery_payload(
            run,
            context,
            has_subscription_service=resolved_subscription_service is not None,
            has_contract_price_service=resolved_contract_price_service is not None,
        ),
        serialize_run=serialize_run,
        serialize_run_detail=serialize_run_detail,
        build_run_response=build_run_response,
        publish_reporting=publish_reporting,
        household_timezone=str(resolved_household_timezone),
    )
    register_config_routes(
        app,
        registry=container.extension_registry,
        function_registry=container.function_registry,
        promotion_handler_registry=container.promotion_handler_registry,
        builtin_packs=container.capability_packs,
        resolved_config_repository=resolved_config_repository,
        external_registry_cache_root=resolved_external_registry_cache_root,
        configured_ingestion_service=configured_ingestion_service,
        require_unsafe_admin=require_unsafe_admin,
        ensure_matching_identifier=ensure_matching_identifier,
        to_jsonable=to_jsonable,
        build_dataset_contract_diff=build_dataset_contract_diff,
        build_column_mapping_diff=build_column_mapping_diff,
    )
    register_contract_routes(
        app,
        capability_packs=container.capability_packs,
        extension_registry=container.extension_registry,
    )
    from packages.pipelines.composition.publication_contract_inputs import (
        build_policy_referenceable_contracts,
    )

    policy_referenceable_contracts = build_policy_referenceable_contracts(
        container.capability_packs,
        extension_registry=container.extension_registry,
    )
    register_policy_routes(
        app,
        resolved_config_repository=resolved_config_repository,
        known_publication_keys=frozenset(
            contract.publication_key
            for contract in policy_referenceable_contracts
        ),
        referenceable_contracts=policy_referenceable_contracts,
        ha_policy_evaluator=ha_policy_evaluator,
    )
    register_decision_routes(
        app,
        resolved_config_repository=resolved_config_repository,
        resolved_reporting_service=reporting_service,
    )
    register_pack_routes(
        app,
        resolved_config_repository=resolved_config_repository,
        capability_packs=container.capability_packs,
        platform_version=current_platform_version(),
    )
    # The approval queue is adapter-agnostic: agent and assistant proposals
    # share it with HA-gated actions, so it exists even without HA wiring.
    resolved_action_proposal_registry = (
        ha_action_proposal_registry
        or build_action_proposal_registry(resolved_config_repository)
    )
    register_control_routes(
        app,
        service=resolved_service,
        resolved_config_repository=resolved_config_repository,
        require_unsafe_admin=require_unsafe_admin,
        serialize_run_detail=serialize_run_detail,
        build_operational_summary=lambda: build_runtime_operational_summary(
            service=resolved_service,
            config_repository=resolved_config_repository,
            load_run_manifest_and_context=load_run_manifest_and_context,
            build_run_recovery=lambda run, context: _build_run_recovery_payload(
                run,
                context,
                has_subscription_service=resolved_subscription_service is not None,
                has_contract_price_service=resolved_contract_price_service is not None,
            ),
        ),
        to_jsonable=to_jsonable,
        resolved_reporting_service=reporting_service,
        action_proposal_registry=resolved_action_proposal_registry,
    )
    register_control_terminal_routes(
        app,
        service=resolved_service,
        resolved_config_repository=resolved_config_repository,
        extension_registry=container.extension_registry,
        function_registry=container.function_registry,
        promotion_handler_registry=container.promotion_handler_registry,
        require_unsafe_admin=require_unsafe_admin,
        build_operational_summary=lambda: build_runtime_operational_summary(
            service=resolved_service,
            config_repository=resolved_config_repository,
            load_run_manifest_and_context=load_run_manifest_and_context,
            build_run_recovery=lambda run, context: _build_run_recovery_payload(
                run,
                context,
                has_subscription_service=resolved_subscription_service is not None,
                has_contract_price_service=resolved_contract_price_service is not None,
            ),
        ),
        record_auth_event=record_auth_event,
        to_jsonable=to_jsonable,
    )
    register_almanac_routes(
        app,
        reporting_service=reporting_service,
        metadata_repository=resolved_service.metadata_repository,
        household_timezone=household_zone(resolved_household_timezone),
        holiday_country=container.settings.holiday_country,
    )
    register_report_routes(
        app,
        service=resolved_service,
        registry=container.extension_registry,
        transformation_service=transformation_service,
        resolved_reporting_service=reporting_service,
        to_jsonable=to_jsonable,
        household_timezone=resolved_household_timezone,
        control_plane_store=resolved_config_repository,
        capability_packs=container.capability_packs,
    )
    register_attention_record_routes(
        app,
        resolved_reporting_service=reporting_service,
        to_jsonable=to_jsonable,
    )
    register_assistant_routes(
        app,
        capability_packs=container.capability_packs,
        extension_registry=container.extension_registry,
        resolved_reporting_service=reporting_service,
        to_jsonable=to_jsonable,
        control_plane=resolved_config_repository,
    )
    register_briefing_routes(
        app,
        resolved_reporting_service=reporting_service,
        control_plane=resolved_config_repository,
        metadata_repository=resolved_service.metadata_repository,
        ha_policy_evaluator=ha_policy_evaluator,
        blob_store=getattr(resolved_service, "blob_store", None),
        household_timezone=resolved_household_timezone,
    )
    register_homelab_routes(
        app,
        transformation_service=transformation_service,
        resolved_reporting_service=reporting_service,
        to_jsonable=to_jsonable,
    )
    register_category_routes(
        app,
        transformation_service=transformation_service,
        resolved_reporting_service=reporting_service,
        to_jsonable=to_jsonable,
    )
    register_ingest_routes(
        app,
        service=resolved_service,
        registry=container.extension_registry,
        configured_ingestion_service=configured_ingestion_service,
        configured_definition_service=container.configured_definition_service,
        resolved_config_repository=resolved_config_repository,
        transformation_service=transformation_service,
        subscription_service=resolved_subscription_service,
        contract_price_service=resolved_contract_price_service,
        budget_service=budget_service,
        loan_service=loan_service,
        require_unsafe_admin=require_unsafe_admin,
        promotion_handler_registry=container.promotion_handler_registry,
        publish_reporting=publish_reporting,
        resolve_configured_ingest_binding=lambda payload: resolve_configured_ingest_binding(
            payload,
            config_repository=resolved_config_repository,
        ),
        build_run_response=respond_finishing_saved,
        require_upload=require_upload,
        serialize_run=serialize_run,
        serialize_promotion=serialize_promotion,
        to_jsonable=to_jsonable,
    )
    register_scenario_routes(
        app,
        transformation_service=transformation_service,
        resolved_reporting_service=reporting_service,
        to_jsonable=to_jsonable,
    )
    register_ha_routes(
        app,
        reporting_service=reporting_service,
        ha_bridge=ha_bridge,
        ha_mqtt_publisher=ha_mqtt_publisher,
        ha_policy_evaluator=ha_policy_evaluator,
        ha_action_dispatcher=ha_action_dispatcher,
        ha_action_proposal_registry=resolved_action_proposal_registry,
        to_jsonable=to_jsonable,
    )
    agent_publication_index = build_agent_publication_index(
        container.capability_packs,
        container.extension_registry,
    )

    publication_key_resolver = PublicationKeyResolver.from_capability_packs(
        container.capability_packs
    )

    def _agent_confidence_lookup(publication_key: str) -> PublicationConfidenceSnapshot | None:
        return get_latest_publication_confidence(
            publication_key,
            resolved_config_repository,
            key_resolver=publication_key_resolver,
        )

    register_action_proposal_routes(
        app,
        action_proposal_registry=resolved_action_proposal_registry,
        ha_action_dispatcher=ha_action_dispatcher,
        publication_names=publication_display_names(agent_publication_index),
        confidence_lookup=_agent_confidence_lookup,
    )
    register_agent_routes(
        app,
        capability_packs=container.capability_packs,
        extension_registry=container.extension_registry,
        resolved_reporting_service=reporting_service,
        publication_semantic_index=agent_publication_index,
        confidence_lookup=_agent_confidence_lookup,
        action_proposal_registry=resolved_action_proposal_registry,
        capability_manifest=_agent_capability_manifest(container.settings),
    )
    register_lineage_routes(
        app,
        control_plane_store=resolved_config_repository,
    )
    register_wallboard_routes(
        app,
        transformation_service=transformation_service,
        resolved_reporting_service=reporting_service,
        run_metadata_repository=resolved_service.metadata_repository,
        action_proposal_registry=resolved_action_proposal_registry,
        ha_action_dispatcher=ha_action_dispatcher,
        household_timezone=resolved_household_timezone,
    )
    adapter_registry = _build_default_adapter_registry()
    adapter_instances = AdapterInstanceRegistry()
    if ha_bridge is not None:
        adapter_instances.register("ha_ingest", HaIngestAdapter(ha_bridge))
    if ha_mqtt_publisher is not None:
        adapter_instances.register(
            "ha_mqtt_publish", HaMqttPublishAdapter(ha_mqtt_publisher)
        )
    if ha_action_dispatcher is not None:
        adapter_instances.register(
            "ha_action", HaActionAdapter(ha_action_dispatcher)
        )
    if prom_federation_worker is not None:
        adapter_instances.register(
            PROMETHEUS_INGEST_MANIFEST.adapter_key,
            PrometheusIngestAdapter(prom_federation_worker),
        )
    register_adapter_routes(
        app,
        adapter_registry=adapter_registry,
        require_unsafe_admin=require_unsafe_admin,
        adapter_instances=adapter_instances,
    )

    return app
