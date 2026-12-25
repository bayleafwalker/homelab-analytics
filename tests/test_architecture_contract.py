from __future__ import annotations

import ast
import inspect
import re
from pathlib import Path

import pytest

from packages.pipelines.promotion import promote_source_asset_run
from packages.shared.extensions import build_builtin_extension_registry

pytestmark = [pytest.mark.architecture]

ROOT = Path(__file__).resolve().parents[1]


def _import_names(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.append(node.module)
    return names


def _transformation_service_module_paths() -> list[Path]:
    pipelines = ROOT / "packages" / "pipelines"
    return [
        pipelines / "transformation_service.py",
        *sorted((pipelines / "transformation_facets").glob("*.py")),
    ]


def test_transformation_service_does_not_import_application_or_reporting_modules() -> None:
    for path in _transformation_service_module_paths():
        imports = _import_names(path)

        assert not any(name.startswith("apps") for name in imports), path


def test_transformation_service_imports_split_domain_modules() -> None:
    imports = [
        name for path in _transformation_service_module_paths() for name in _import_names(path)
    ]

    assert "packages.pipelines.transformation_domain_registry" in imports
    assert "packages.pipelines.transformation_refresh_registry" in imports
    assert "packages.domains.finance.pipelines.transformation_transactions" in imports
    assert "packages.domains.finance.pipelines.transformation_subscriptions" in imports
    assert "packages.domains.finance.pipelines.transformation_contract_prices" in imports
    assert "packages.domains.homelab.pipelines.transformation_home_automation" in imports
    assert "packages.domains.homelab.pipelines.transformation_homelab" in imports
    assert "packages.domains.homelab.pipelines.transformation_infrastructure" in imports
    assert "packages.domains.utilities.pipelines.transformation_utilities" in imports
    assert "packages.domains.overview.pipelines.transformation_overview" in imports


def test_transformation_service_composes_every_facet_without_method_overlap() -> None:
    import importlib

    from packages.pipelines.transformation_facets.base import TransformationFacetBase
    from packages.pipelines.transformation_service import TransformationService

    facet_dir = ROOT / "packages" / "pipelines" / "transformation_facets"
    facets = []
    for path in sorted(facet_dir.glob("*.py")):
        if path.stem in {"__init__", "base"}:
            continue
        module = importlib.import_module(f"packages.pipelines.transformation_facets.{path.stem}")
        facets.extend(
            obj
            for obj in vars(module).values()
            if isinstance(obj, type)
            and issubclass(obj, TransformationFacetBase)
            and obj is not TransformationFacetBase
            and obj.__module__ == module.__name__
        )
    assert facets
    for facet in facets:
        assert facet in TransformationService.__mro__, facet

    owners: dict[str, str] = {}
    for cls in (TransformationService, *facets):
        for name in vars(cls):
            if name.startswith("__"):
                continue
            assert name not in owners, f"{name} defined in {owners.get(name)} and {cls.__name__}"
            owners[name] = cls.__name__


def test_shared_external_registry_does_not_import_domain_manifests() -> None:
    imports = _import_names(ROOT / "packages" / "shared" / "external_registry.py")

    assert not any(name.startswith("packages.domains.") for name in imports)
    assert "packages.pipelines.household_reporting" not in imports
    assert "packages.pipelines.composition.current_dimension_contracts" not in imports
    assert "packages.platform.capability_types" in imports


def test_architecture_docs_are_classified_as_platform_or_cross_cutting() -> None:
    for path in sorted((ROOT / "docs" / "architecture").glob("*.md")):
        source = path.read_text()
        assert "**Classification:** " in source


def test_ambiguous_pipeline_files_have_explicit_wp1e_classification() -> None:
    source = (
        ROOT / "docs" / "architecture" / "pipeline-ambiguity-classification.md"
    ).read_text()

    # APP files completed migration to packages/domains/finance/pipelines/ in sprint #56-57
    assert "packages/domains/finance/pipelines/asset_models.py" in source
    assert "packages/domains/finance/pipelines/asset_register.py" in source
    assert "packages/domains/finance/pipelines/asset_register_service.py" in source
    assert "packages/domains/finance/pipelines/transformation_assets.py" in source
    # contracts.py remains a JUSTIFIED-MIXED kernel-adjacent helper
    assert "`packages/pipelines/contracts.py`" in source
    assert "JUSTIFIED-MIXED" in source


def test_app_reporting_paths_do_not_compute_cashflow_from_landing_service() -> None:
    api_source = (ROOT / "apps" / "api" / "routes" / "report_routes.py").read_text()
    web_dashboard_source = (ROOT / "apps" / "web" / "frontend" / "app" / "overview" / "page.js").read_text()
    web_backend_source = (ROOT / "apps" / "web" / "frontend" / "lib" / "backend.ts").read_text()

    legacy_call_re = re.compile(r"(?<![A-Za-z0-9_])service\.get_monthly_cashflow\(")
    direct_transform_re = re.compile(
        r"(?<![A-Za-z0-9_])transformation_service\.get_monthly_cashflow\("
    )

    assert legacy_call_re.search(api_source) is None
    assert direct_transform_re.search(api_source) is None
    assert "resolved_reporting_service.get_monthly_cashflow(" in api_source
    assert "getMonthlyCashflow" in web_dashboard_source
    assert "HOMELAB_ANALYTICS_API_BASE_URL" in web_backend_source
    assert "ReportingService(" not in web_dashboard_source


def test_app_reporting_routes_flow_through_reporting_service_contract() -> None:
    api_source = (ROOT / "apps" / "api" / "routes" / "report_routes.py").read_text()
    api_app_source = (ROOT / "apps" / "api" / "app.py").read_text()
    scenario_routes_source = (ROOT / "apps" / "api" / "routes" / "scenario_routes.py").read_text()
    worker_ingest_source = (
        ROOT / "apps" / "worker" / "command_handlers" / "ingest_commands.py"
    ).read_text()
    worker_control_plane_source = (ROOT / "apps" / "worker" / "control_plane.py").read_text()

    assert "resolved_reporting_service.get_transformation_audit(" in api_source
    assert "reporting_service=resolved_reporting_service" in api_source
    assert "resolved_reporting_service=reporting_service" in api_app_source
    assert "resolved_reporting_service.get_homelab_cost_benefit_baseline()" in scenario_routes_source
    assert "publish_promotion_reporting(" in api_app_source
    assert "publish_promotion_reporting(" in worker_ingest_source
    assert "publish_promotion_reporting(" in worker_control_plane_source


def test_runtime_builders_preserve_published_vs_warehouse_reporting_boundary() -> None:
    api_main_source = (ROOT / "apps" / "api" / "main.py").read_text()
    runtime_support_source = (ROOT / "apps" / "runtime_support.py").read_text()
    platform_builder_source = (
        ROOT / "packages" / "platform" / "runtime" / "builder.py"
    ).read_text()
    web_main_source = (ROOT / "apps" / "web" / "main.py").read_text()
    web_app_source = (ROOT / "apps" / "web" / "app.py").read_text()
    worker_runtime_source = (ROOT / "apps" / "worker" / "runtime.py").read_text()

    # API uses PUBLISHED mode for postgres, WAREHOUSE otherwise — checked in api/main.py
    assert "ReportingAccessMode.PUBLISHED" in api_main_source
    assert 'settings.reporting_backend.lower() == "postgres"' in api_main_source
    assert "from apps import runtime_support as _runtime_support" in api_main_source
    assert "def build_service(" not in api_main_source
    assert "def build_transformation_service(" not in api_main_source
    assert "def build_reporting_service(" not in api_main_source
    # Pipeline registry loading and catalog sync live in the shared platform builder
    assert "build_pipeline_registries(" in platform_builder_source
    assert "sync_pipeline_catalog(" in platform_builder_source
    assert "domain_registry=pipeline_registries.transformation_domain_registry" in platform_builder_source
    assert "build_transformation_service(" in platform_builder_source
    assert "build_reporting_service(" in platform_builder_source
    assert "def build_service(" in runtime_support_source
    assert "def build_transformation_service(" in runtime_support_source
    assert "def build_reporting_service(" in runtime_support_source
    assert "def build_lazy_transformation_service(" in runtime_support_source
    assert "build_container(" in runtime_support_source
    assert "access_mode: ReportingAccessMode = ReportingAccessMode.WAREHOUSE" in runtime_support_source
    # The shared helper defaults worker-facing reporting to WAREHOUSE mode.
    assert "from apps import runtime_support as _runtime_support" in worker_runtime_source
    assert "def build_service(" not in worker_runtime_source
    assert "def build_transformation_service(" not in worker_runtime_source
    assert "def build_reporting_service(" not in worker_runtime_source
    assert "build_web_environment" in web_main_source
    assert "HOMELAB_ANALYTICS_API_BASE_URL" in web_app_source


def test_stage1_carryover_docs_name_remaining_dimension_and_completed_fact() -> None:
    roadmap = (ROOT / "docs" / "plans" / "household-operating-platform-roadmap.md").read_text()
    backlog = (ROOT / "docs" / "plans" / "non-finance-domain-backlog.md").read_text()
    semantic_contracts = (ROOT / "docs" / "architecture" / "semantic-contracts.md").read_text()
    requirements = (ROOT / "requirements" / "data-platform.md").read_text()

    assert "`dim_household_member`" in roadmap
    assert "`fact_balance_snapshot`" in roadmap
    assert "Publication-semantic guidance for the current-dimension path" in roadmap
    assert "`dim_household_member`" in backlog
    assert "publication semantics and the current-dimension path" in backlog
    assert "When a shared dimension is promoted, update the relevant requirements entry and publication contract in the same change." in semantic_contracts
    # dim_household_member is now implemented (Sprint Q) — gap note removed from semantic-contracts.md.
    assert "`dim_household_member`" in semantic_contracts
    assert "implemented as the Stage 1 point-in-time balance fact across account and loan balances" in semantic_contracts
    assert "`fact_balance_snapshot`" in requirements
    assert "publication-semantic follow-up is tracked in `docs/architecture/semantic-contracts.md`" in requirements
    # dim_household_member shipped in Sprint Q — requirements updated to reflect completion.
    assert "dim_household_member` shipped in Sprint Q closing the last Stage 1 dimension gap" in requirements


def test_blessed_deployment_profiles_are_consistent_across_operator_docs() -> None:
    config = (ROOT / "docs" / "runbooks" / "configuration.md").read_text()
    freshness = (ROOT / "docs" / "product" / "source-freshness-workflow.md").read_text()

    for profile in [
        "Local demo/dev",
        "Single-user homelab",
        "Shared OIDC deployment",
    ]:
        assert profile in config
        assert profile in freshness

    assert "SQLite control plane, DuckDB warehouse, filesystem landing" in config
    assert "Postgres control plane/reporting, DuckDB warehouse, filesystem landing" in config
    assert "Postgres control plane/reporting, DuckDB warehouse, S3 landing" in config
    assert "Profile choice determines how the operator authenticates, where landing payloads live" in freshness


def test_operator_onboarding_docs_pin_demo_first_and_next_action_flow() -> None:
    contracts = (ROOT / "docs" / "product" / "finance-source-contracts.md").read_text()
    freshness = (ROOT / "docs" / "product" / "source-freshness-workflow.md").read_text()
    examples_readme = (
        ROOT / "docs" / "examples" / "finance-source-contracts" / "README.md"
    ).read_text()
    docs_readme = (ROOT / "docs" / "README.md").read_text()
    product_readme = (ROOT / "docs" / "product" / "README.md").read_text()

    assert "demo-first" in contracts
    assert "seed the demo bundle" in contracts
    assert "example bundle index in `docs/examples/finance-source-contracts/README.md`" in contracts
    assert "OP account CSV" in contracts
    assert "OP Gold invoice" in contracts
    assert "Revolut personal account CSV" in contracts
    assert "credit registry snapshot" in contracts
    assert "fix the source file and re-upload" in contracts
    assert "open the failed run" in contracts
    assert "repair the source binding" in contracts
    assert "When a source is overdue, the operator should be prompted to fetch the missing export" in contracts
    assert "demo-first" in freshness
    assert "one real source at a time" in freshness
    assert "upload the missing export" in freshness
    assert "open the failed run" in freshness
    assert "repair the source binding" in freshness
    assert "docs/examples/finance-source-contracts/README.md" in freshness
    assert "op-account-csv.md" in examples_readme
    assert "op-gold-invoice.md" in examples_readme
    assert "revolut-personal-account-csv.md" in examples_readme
    assert "credit-registry-snapshot.md" in examples_readme
    assert "source-freshness-workflow.md" in product_readme
    assert "manual-reference-inputs.md" in product_readme
    assert "product/source-freshness-workflow.md" in docs_readme
    assert "examples/finance-source-contracts/README.md" in docs_readme


def test_configuration_doc_separates_supported_defaults_from_overrides() -> None:
    config = (ROOT / "docs" / "runbooks" / "configuration.md").read_text()

    assert "The supported path is the three blessed deployment profiles above." in config
    assert "## Supported defaults: data and storage" in config
    assert "## Supported defaults: backend selection" in config
    assert "## Supported defaults: authentication" in config
    assert "## Supported defaults: oidc" in config
    assert "### Compatibility overrides" in config
    assert "The following settings are escape hatches or compatibility shims" in config
    assert "packages.shared.auth` is a frozen compatibility shim" in config
    assert "Legacy auth-mode migration policy:" in config
    assert "### Power-user override: trusted proxy mode" in config
    assert "### Power-user override: machine jwt federation" in config
    assert "### Power-user override: extensions" in config
    assert "### Secret references" in config


def test_security_requirements_freeze_shared_auth_compatibility_path() -> None:
    requirements = (ROOT / "requirements" / "security-and-operations.md").read_text()

    assert "compatibility-only at the configuration boundary" in requirements
    assert "frozen as a compatibility-only configuration input" in requirements


def test_stage6_adapter_docs_pin_typed_runtime_status_boundaries() -> None:
    integration_adapters = (
        ROOT / "docs" / "architecture" / "integration-adapters.md"
    ).read_text()
    homeassistant_hub = (
        ROOT / "docs" / "architecture" / "homeassistant-integration-hub.md"
    ).read_text()
    ha_bridge_ingest_api = (
        ROOT / "docs" / "architecture" / "ha-bridge-ingest-api.md"
    ).read_text()
    docs_readme = (ROOT / "docs" / "README.md").read_text()
    roadmap = (ROOT / "docs" / "plans" / "household-operating-platform-roadmap.md").read_text()
    decisions = (
        ROOT / "docs" / "decisions" / "household-operating-platform-direction.md"
    ).read_text()

    assert "### Runtime status" in integration_adapters
    assert "should stay typed" in integration_adapters
    assert "activation state" in integration_adapters
    assert "### Health and reporting model" in integration_adapters
    assert "enabled" in integration_adapters
    assert "connected" in integration_adapters
    assert "last_*_at" in integration_adapters
    assert "*_count" in integration_adapters
    assert "### Lifecycle expectations" in integration_adapters
    assert "live handles, counters, or last-seen timestamps" in integration_adapters
    assert "checkpoint recovery" in integration_adapters
    assert "approval gates" in integration_adapters
    assert "The reference mapping is intentionally narrow" in integration_adapters
    assert "one health vocabulary" in homeassistant_hub
    assert "bridge, MQTT, and action endpoints" in homeassistant_hub
    assert "ha-bridge-ingest-api.md" in homeassistant_hub
    assert "architecture/ha-bridge-ingest-api.md" in docs_readme
    assert "/api/ingest/ha-bridge/states" in ha_bridge_ingest_api
    assert "ha-bridge:ingest" in ha_bridge_ingest_api
    assert "canonical_entity_id" in ha_bridge_ingest_api
    assert "Retry-After" in ha_bridge_ingest_api
    assert "shared typed runtime snapshot" in roadmap
    assert "typed health/status" in roadmap
    assert "typed health/status model" in decisions
    assert "typed status models for bridge and action surfaces" in homeassistant_hub


def test_worker_main_delegates_to_runtime_and_command_handlers() -> None:
    worker_main_source = (ROOT / "apps" / "worker" / "main.py").read_text()
    worker_handler_init_source = (
        ROOT / "apps" / "worker" / "command_handlers" / "__init__.py"
    ).read_text()

    assert "build_worker_runtime(" in worker_main_source
    assert "dispatch_worker_command(" in worker_main_source
    assert "build_worker_command_handlers()" in worker_handler_init_source
    assert '"watch-schedule-dispatches"' in worker_handler_init_source


def test_api_app_imports_shared_support_modules() -> None:
    imports = _import_names(ROOT / "apps" / "api" / "app.py")

    assert "apps.api.auth_runtime" in imports
    assert "apps.api.support" in imports
    assert "apps.api.runtime_state" in imports


def test_config_routes_validate_transformation_packages_against_loaded_handlers() -> None:
    api_app_source = (ROOT / "apps" / "api" / "app.py").read_text()
    config_route_source = (ROOT / "apps" / "api" / "routes" / "config_routes.py").read_text()
    worker_ingest_source = (
        ROOT / "apps" / "worker" / "command_handlers" / "ingest_commands.py"
    ).read_text()

    assert "get_default_promotion_handler_registry()" in api_app_source
    assert "promotion_handler_registry=resolved_promotion_handler_registry" in api_app_source
    assert "promotion_handler_registry: PromotionHandlerRegistry" in config_route_source
    assert "promotion_handler_registry=promotion_handler_registry" in config_route_source
    assert "promotion_handler_registry=runtime.promotion_handler_registry" in worker_ingest_source


def test_promotion_orchestration_imports_shared_registry_contracts() -> None:
    imports = _import_names(ROOT / "packages" / "pipelines" / "promotion.py")
    household_handler_imports = _import_names(
        ROOT / "packages" / "pipelines" / "household_promotion_handlers.py"
    )
    promotion_registry_imports = _import_names(
        ROOT / "packages" / "pipelines" / "promotion_registry.py"
    )
    extension_registry_imports = _import_names(
        ROOT / "packages" / "pipelines" / "extension_registries.py"
    )

    assert "packages.pipelines.promotion_registry" in imports
    assert "packages.pipelines.household_promotion_handlers" in imports
    assert "packages.pipelines.promotion_types" in imports
    assert "packages.pipelines.promotion_registry" in household_handler_imports
    assert "packages.pipelines.transformation_domain_registry" in promotion_registry_imports
    assert "packages.pipelines.pipeline_catalog" in extension_registry_imports


def test_reporting_service_imports_shared_builtin_reporting_registry() -> None:
    imports = _import_names(ROOT / "packages" / "pipelines" / "reporting_service.py")

    assert "packages.pipelines.household_reporting" in imports


def test_postgres_ingestion_backend_imports_split_catalog_modules() -> None:
    imports = _import_names(ROOT / "packages" / "storage" / "postgres_ingestion_config.py")

    assert "packages.storage.control_plane_snapshot" in imports
    assert "packages.storage.migration_runner" in imports
    assert "packages.storage.postgres_asset_definition_catalog" in imports
    assert "packages.storage.postgres_auth_control_plane" in imports
    assert "packages.storage.postgres_control_plane_schema" not in imports
    assert "packages.storage.postgres_execution_control_plane" in imports
    assert "packages.storage.postgres_provenance_control_plane" in imports
    assert "packages.storage.postgres_source_contract_catalog" in imports
    assert "packages.storage.ingestion_config" not in imports


def test_sqlite_ingestion_backend_imports_split_catalog_modules() -> None:
    imports = _import_names(ROOT / "packages" / "storage" / "ingestion_config.py")

    assert "packages.storage.ingestion_catalog" in imports
    assert "packages.storage.control_plane_snapshot" in imports
    assert "packages.storage.migration_runner" not in imports
    assert "packages.storage.sqlite_asset_definition_catalog" in imports
    assert "packages.storage.sqlite_auth_control_plane" in imports
    assert "packages.storage.sqlite_control_plane_schema" in imports
    assert "packages.storage.sqlite_execution_control_plane" in imports
    assert "packages.storage.sqlite_provenance_control_plane" in imports
    assert "packages.storage.sqlite_source_contract_catalog" in imports


def test_postgres_run_metadata_backend_uses_migration_runner() -> None:
    imports = _import_names(ROOT / "packages" / "storage" / "postgres_run_metadata.py")
    assert "packages.storage.migration_runner" in imports
    source = (ROOT / "packages" / "storage" / "postgres_run_metadata.py").read_text()
    assert "migrations/postgres_run_metadata" in source


def test_app_and_web_routes_are_auth_protected_when_local_auth_is_enabled() -> None:
    api_source = (ROOT / "apps" / "api" / "app.py").read_text()
    auth_runtime_source = (ROOT / "apps" / "api" / "auth_runtime.py").read_text()
    auth_route_source = (
        ROOT / "apps" / "api" / "routes" / "auth_management_routes.py"
    ).read_text()
    control_route_source = (ROOT / "apps" / "api" / "routes" / "control_routes.py").read_text()
    ingest_route_source = (ROOT / "apps" / "api" / "routes" / "ingest_routes.py").read_text()
    run_route_source = (ROOT / "apps" / "api" / "routes" / "run_routes.py").read_text()
    api_main_source = (ROOT / "apps" / "api" / "main.py").read_text()
    web_backend_source = (ROOT / "apps" / "web" / "frontend" / "lib" / "backend.ts").read_text()
    web_control_page = (
        ROOT / "apps" / "web" / "frontend" / "app" / "control" / "page.js"
    ).read_text()
    web_control_catalog_page = (
        ROOT / "apps" / "web" / "frontend" / "app" / "control" / "catalog" / "page.js"
    ).read_text()
    web_dataset_contract_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "catalog"
        / "dataset-contracts"
        / "route.js"
    ).read_text()
    web_column_mapping_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "catalog"
        / "column-mappings"
        / "route.js"
    ).read_text()
    web_preview_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "control" / "catalog" / "preview" / "route.js"
    ).read_text()
    web_control_execution_page = (
        ROOT / "apps" / "web" / "frontend" / "app" / "control" / "execution" / "page.js"
    ).read_text()
    web_upload_page = (
        ROOT / "apps" / "web" / "frontend" / "app" / "upload" / "page.js"
    ).read_text()
    web_upload_route_helper = (
        ROOT / "apps" / "web" / "frontend" / "lib" / "upload-route.js"
    ).read_text()
    web_upload_configured_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "upload" / "configured-csv" / "route.js"
    ).read_text()
    web_run_detail_page = (
        ROOT / "apps" / "web" / "frontend" / "app" / "runs" / "[runId]" / "page.js"
    ).read_text()
    web_source_system_update_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "catalog"
        / "source-systems"
        / "[sourceSystemId]"
        / "route.js"
    ).read_text()
    web_source_asset_update_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "catalog"
        / "source-assets"
        / "[sourceAssetId]"
        / "route.js"
    ).read_text()
    web_source_asset_archive_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "catalog"
        / "source-assets"
        / "[sourceAssetId]"
        / "archive"
        / "route.js"
    ).read_text()
    web_source_asset_delete_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "catalog"
        / "source-assets"
        / "[sourceAssetId]"
        / "delete"
        / "route.js"
    ).read_text()
    web_ingestion_definition_update_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "ingestion-definitions"
        / "[ingestionDefinitionId]"
        / "route.js"
    ).read_text()
    web_ingestion_definition_archive_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "ingestion-definitions"
        / "[ingestionDefinitionId]"
        / "archive"
        / "route.js"
    ).read_text()
    web_ingestion_definition_delete_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "ingestion-definitions"
        / "[ingestionDefinitionId]"
        / "delete"
        / "route.js"
    ).read_text()
    web_schedule_update_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "execution-schedules"
        / "[scheduleId]"
        / "route.js"
    ).read_text()
    web_schedule_archive_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "execution-schedules"
        / "[scheduleId]"
        / "archive"
        / "route.js"
    ).read_text()
    web_schedule_delete_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "execution-schedules"
        / "[scheduleId]"
        / "delete"
        / "route.js"
    ).read_text()
    web_schedule_dispatch_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "schedule-dispatches"
        / "route.js"
    ).read_text()
    web_dispatch_detail_page = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "dispatches"
        / "[dispatchId]"
        / "page.js"
    ).read_text()
    web_dispatch_retry_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "execution"
        / "dispatches"
        / "[dispatchId]"
        / "retry"
        / "route.js"
    ).read_text()
    web_login_page = (ROOT / "apps" / "web" / "frontend" / "app" / "login" / "page.js").read_text()
    web_login_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "auth" / "login" / "route.js"
    ).read_text()
    web_callback_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "auth" / "callback" / "route.js"
    ).read_text()
    web_logout_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "auth" / "logout" / "route.js"
    ).read_text()
    web_ready_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "ready" / "route.js"
    ).read_text()
    web_service_token_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "control" / "service-tokens" / "route.js"
    ).read_text()
    web_service_token_revoke_route = (
        ROOT
        / "apps"
        / "web"
        / "frontend"
        / "app"
        / "control"
        / "service-tokens"
        / "[tokenId]"
        / "revoke"
        / "route.js"
    ).read_text()
    web_service_token_panel = (
        ROOT / "apps" / "web" / "frontend" / "components" / "service-token-panel.js"
    ).read_text()
    web_run_retry_route = (
        ROOT / "apps" / "web" / "frontend" / "app" / "runs" / "[runId]" / "retry" / "route.js"
    ).read_text()
    web_main_source = (ROOT / "apps" / "web" / "main.py").read_text()

    api_auth_policies_source = (ROOT / "apps" / "api" / "auth_policies.py").read_text()
    assert "register_auth_middleware(" in api_source
    assert "build_auth_event_recorder(" in api_source
    assert "API_ROUTE_AUTHORIZATION_LOOKUP" in auth_runtime_source
    assert "Authentication required." in auth_runtime_source
    assert "CSRF validation failed." in auth_runtime_source
    assert "API_ROUTE_POLICY_CATALOG" in api_auth_policies_source
    assert "RouteAuthorizationLookup(API_ROUTE_POLICY_CATALOG)" in api_auth_policies_source
    assert '"/auth/users"' in api_auth_policies_source
    assert '"/auth/service-tokens"' in api_auth_policies_source
    assert '"/control/auth-audit"' in api_auth_policies_source
    assert '"/auth/users"' in auth_route_source
    assert '"/auth/service-tokens"' in auth_route_source
    assert '"/control/auth-audit"' in auth_route_source
    assert '"/control/source-lineage"' in control_route_source
    assert '"/control/publication-audit"' in control_route_source
    assert '"/control/schedule-dispatches"' in control_route_source
    assert '"/control/operational-summary"' in control_route_source
    assert '"/ready"' in api_source
    assert '"/ingest/configured-csv"' in ingest_route_source
    assert '"/api/ingest/ha-bridge/states"' in ingest_route_source
    assert '"/transformations/{extension_key}"' in ingest_route_source
    assert '"/runs/{run_id}/retry"' in run_route_source
    assert "register_auth_routes(" in api_source
    assert "register_ingest_routes(" in api_source
    # auth_mode is resolved from container.settings inside app.py
    assert "resolved_auth_mode" in api_source
    assert "session_manager=build_session_manager(resolved_settings)" in api_main_source
    assert "oidc_provider=build_oidc_provider(resolved_settings)" in api_main_source
    # admin bootstrap happens in the shared platform builder (called from api/main.py via build_container)
    platform_builder_source = (
        ROOT / "packages" / "platform" / "runtime" / "builder.py"
    ).read_text()
    assert "maybe_bootstrap_local_admin" in platform_builder_source
    assert 'action="/auth/login"' in web_login_page
    assert "Sign In with OIDC" in web_login_page
    assert 'backendRequest("get", "/auth/login"' in web_login_route
    assert 'backendRequest("get", "/auth/callback"' in web_callback_route
    assert 'backendRequest("post", "/auth/logout"' in web_logout_route
    assert 'status: "ready"' in web_ready_route
    assert 'outboundHeaders.set("x-csrf-token", csrfToken)' in web_backend_source
    assert "getLocalUsers" in web_control_page
    assert "getAuthAuditEvents" in web_control_page
    assert "getOperationalSummary" in web_control_page
    assert "getServiceTokens" in web_control_page
    assert 'backendJsonRequest("post", "/auth/service-tokens"' in web_service_token_route
    assert "/auth/service-tokens/{token_id}/revoke" in web_service_token_revoke_route
    assert 'fetch("/control/service-tokens"' in web_service_token_panel
    assert "expiring soon" in web_service_token_panel
    assert "getSourceSystems" in web_control_catalog_page
    assert "getSourceAssets" in web_control_catalog_page
    assert "getDatasetContracts({ includeArchived: true })" in web_control_catalog_page
    assert "getColumnMappings({ includeArchived: true })" in web_control_catalog_page
    assert "getOperationalSummary" in web_control_catalog_page
    assert "MappingPreviewPanel" in web_control_catalog_page
    assert "/config/dataset-contracts" in web_dataset_contract_route
    assert "/config/column-mappings" in web_column_mapping_route
    assert "backendJsonRequest" in web_preview_route
    assert '"/config/column-mappings/preview"' in web_preview_route
    assert "getIngestionDefinitions" in web_control_execution_page
    assert "getExecutionSchedules" in web_control_execution_page
    assert "getOperationalSummary" in web_control_execution_page
    assert "Recovered stale dispatches" in web_control_execution_page
    assert "Worker heartbeats" in web_control_execution_page
    assert "Stale running dispatches" in web_control_execution_page
    assert "Manual Uploads" in web_upload_page
    assert "getSourceAssets({ includeArchived: true })" in web_upload_page
    assert "backendRequest(backendPath" in web_upload_route_helper
    assert "encodeUploadFeedback" in web_upload_route_helper
    assert "parseFeedback" in web_upload_page
    assert 'backendPath: "/ingest/configured-csv"' in web_upload_configured_route
    assert "getRun" in web_run_detail_page
    assert "getSourceLineage" in web_run_detail_page
    assert "getPublicationAudit" in web_run_detail_page
    assert "getTransformationAudit" in web_run_detail_page
    assert "Retry run" in web_run_detail_page
    assert '"/config/source-systems/{source_system_id}"' in web_source_system_update_route
    assert '"/config/source-assets/{source_asset_id}"' in web_source_asset_update_route
    assert '"/config/source-assets/{source_asset_id}/archive"' in web_source_asset_archive_route
    assert '"/config/source-assets/{source_asset_id}"' in web_source_asset_delete_route
    assert (
        '"/config/ingestion-definitions/{ingestion_definition_id}"'
        in web_ingestion_definition_update_route
    )
    assert (
        '"/config/ingestion-definitions/{ingestion_definition_id}/archive"'
        in web_ingestion_definition_archive_route
    )
    assert (
        '"/config/ingestion-definitions/{ingestion_definition_id}"'
        in web_ingestion_definition_delete_route
    )
    assert '"/config/execution-schedules/{schedule_id}"' in web_schedule_update_route
    assert '"/config/execution-schedules/{schedule_id}/archive"' in web_schedule_archive_route
    assert '"/config/execution-schedules/{schedule_id}"' in web_schedule_delete_route
    web_dispatch_route_helper = (
        ROOT / "apps" / "web" / "frontend" / "lib" / "execution-dispatch-routes.js"
    ).read_text()
    assert 'backendRequest("post", "/control/schedule-dispatches"' in web_dispatch_route_helper
    assert '"/control/schedule-dispatches/{dispatch_id}/retry"' in web_dispatch_route_helper
    assert 'createScheduleDispatchHandler({ basePath: "/control/execution" })' in (
        web_schedule_dispatch_route
    )
    assert "getScheduleDispatch" in web_dispatch_detail_page
    assert "Requeue dispatch" in web_dispatch_detail_page
    assert "Claim expires" in web_dispatch_detail_page
    assert "Failure reason" in web_dispatch_detail_page
    assert "createScheduleDispatchRetryHandler" in web_dispatch_retry_route
    assert "retry_of=${dispatchId}" in web_dispatch_retry_route
    assert 'backendJsonRequest("post", "/runs/{run_id}/retry"' in web_run_retry_route
    assert "build_web_environment" in web_main_source
    assert "resolved_api_base_url" in web_main_source


def test_executable_reporting_extensions_declare_explicit_data_access() -> None:
    registry = build_builtin_extension_registry()

    executable_reporting_extensions = [
        extension
        for extension in registry.list_extensions("reporting")
        if extension.handler is not None
    ]

    assert executable_reporting_extensions
    assert all(
        extension.data_access in {"published", "warehouse"}
        for extension in executable_reporting_extensions
    )
    assert (
        registry.get_extension("reporting", "monthly_cashflow_summary").data_access == "published"
    )


def test_source_asset_promotion_resolves_transformation_package_from_configuration() -> None:
    source = inspect.getsource(promote_source_asset_run)

    assert "source_asset.transformation_package_id" in source
    assert "config_repository.get_transformation_package" in source
    assert "run.header" not in source


# ---------------------------------------------------------------------------
# New boundary rules (Phase 4): platform/domains/adapters layer enforcement
# ---------------------------------------------------------------------------


def _collect_imports_in_dir(directory: Path) -> list[str]:
    """Return all import module names found in Python files under `directory`."""
    all_imports: list[str] = []
    for py_file in directory.rglob("*.py"):
        if "__pycache__" in py_file.parts:
            continue
        all_imports.extend(_import_names(py_file))
    return all_imports


def test_domains_do_not_import_from_apps() -> None:
    domains_dir = ROOT / "packages" / "domains"
    imports = _collect_imports_in_dir(domains_dir)
    app_imports = [imp for imp in imports if imp.startswith("apps.")]
    assert not app_imports, (
        f"packages/domains must not import from apps.* — found: {app_imports}"
    )


def test_domains_do_not_import_from_adapters() -> None:
    domains_dir = ROOT / "packages" / "domains"
    imports = _collect_imports_in_dir(domains_dir)
    adapter_imports = [imp for imp in imports if imp.startswith("packages.adapters.")]
    assert not adapter_imports, (
        f"packages/domains must not import from packages.adapters.* — found: {adapter_imports}"
    )


def test_platform_auth_does_not_import_from_apps() -> None:
    auth_dir = ROOT / "packages" / "platform" / "auth"
    imports = _collect_imports_in_dir(auth_dir)
    app_imports = [imp for imp in imports if imp.startswith("apps.")]
    assert not app_imports, (
        f"packages/platform/auth must not import from apps.* — found: {app_imports}"
    )


def test_platform_does_not_import_from_domains() -> None:
    """Platform layer must have zero imports from packages.domains (ADR §8.1)."""
    platform_dir = ROOT / "packages" / "platform"
    imports = _collect_imports_in_dir(platform_dir)
    domain_imports = [imp for imp in imports if imp.startswith("packages.domains.")]
    assert not domain_imports, (
        f"packages/platform must not import from packages.domains.* — found: {domain_imports}"
    )


def test_shared_does_not_import_from_domains() -> None:
    """Shared layer must not import app-domain modules directly."""
    shared_dir = ROOT / "packages" / "shared"
    imports = _collect_imports_in_dir(shared_dir)
    domain_imports = [imp for imp in imports if imp.startswith("packages.domains.")]
    assert not domain_imports, (
        f"packages/shared must not import from packages.domains.* — found: {domain_imports}"
    )


def test_shared_does_not_import_from_pipelines() -> None:
    """Shared layer must not import from the mixed-pipeline layer (WP-7)."""
    shared_dir = ROOT / "packages" / "shared"
    imports = _collect_imports_in_dir(shared_dir)
    pipeline_imports = [imp for imp in imports if imp.startswith("packages.pipelines.")]
    assert not pipeline_imports, (
        f"packages/shared must not import from packages.pipelines.* — found: {pipeline_imports}"
    )


def test_apps_and_packages_do_not_import_shared_auth_shim() -> None:
    """Runtime code should import platform/shared contracts directly."""
    runtime_dirs = [ROOT / "apps", ROOT / "packages"]
    imports: list[str] = []
    for directory in runtime_dirs:
        imports.extend(_collect_imports_in_dir(directory))
    shim_imports = [imp for imp in imports if imp == "packages.shared.auth"]
    assert not shim_imports, (
        "Runtime code must not import packages.shared.auth; use "
        "packages.platform.auth.* or packages.shared.auth_modes directly."
    )


def _is_reexport_shim(path: Path) -> bool:
    """True when a module only re-exports another module (star import or globals().update)."""
    source = path.read_text()
    tree = ast.parse(source, filename=str(path))
    body = [
        node
        for node in tree.body
        if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))
    ]
    if not body:
        return False
    has_star_import = any(
        isinstance(node, ast.ImportFrom) and any(alias.name == "*" for alias in node.names)
        for node in body
    )
    has_globals_update = "globals().update" in source
    only_reexport_statements = all(
        isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign, ast.Expr)) for node in body
    )
    return (has_star_import or has_globals_update) and only_reexport_statements


def test_no_backward_compat_reexport_shims_remain() -> None:
    """Moved modules must be imported from their canonical home, not via re-export shims."""
    shims = sorted(
        str(py_file.relative_to(ROOT))
        for directory in (ROOT / "apps", ROOT / "packages")
        for py_file in directory.rglob("*.py")
        if "__pycache__" not in py_file.parts and _is_reexport_shim(py_file)
    )
    assert not shims, (
        "Backward-compat re-export shims must not be reintroduced; import the canonical "
        f"module directly — found: {shims}"
    )


def test_platform_runtime_builder_accepts_packs_via_parameter() -> None:
    """Builder must accept capability packs as a parameter, not import domain packs directly."""
    builder_source = (ROOT / "packages" / "platform" / "runtime" / "builder.py").read_text()
    # Builder must accept packs via parameter and validate them
    assert "capability_packs" in builder_source
    assert "pack.validate()" in builder_source
    # Builder must NOT import any specific domain pack
    assert "packages.domains" not in builder_source


def test_app_container_no_longer_exposes_finance_specific_typed_fields() -> None:
    container_source = (ROOT / "packages" / "platform" / "runtime" / "container.py").read_text()
    assert "CapabilityPack" in container_source
    assert "service: AccountTransactionService" not in container_source
    assert "subscription_service" not in container_source
    assert "contract_price_service" not in container_source
    assert "finance_pack" not in container_source


def test_current_dimension_contract_instances_live_outside_platform_module() -> None:
    platform_current_dimension_source = (
        ROOT / "packages" / "platform" / "current_dimension_contracts.py"
    ).read_text()
    publication_contract_source = (
        ROOT / "packages" / "platform" / "publication_contracts.py"
    ).read_text()
    contract_routes_source = (
        ROOT / "apps" / "api" / "routes" / "contract_routes.py"
    ).read_text()
    assistant_routes_source = (
        ROOT / "apps" / "api" / "routes" / "assistant_routes.py"
    ).read_text()
    composition_current_dimension_source = (
        ROOT / "packages" / "pipelines" / "composition" / "current_dimension_contracts.py"
    ).read_text()

    assert "CURRENT_DIMENSION_CONTRACTS" not in platform_current_dimension_source
    assert "CurrentDimensionContractDefinition" in platform_current_dimension_source
    assert "packages.pipelines.composition.current_dimension_contracts" not in publication_contract_source
    assert "current_dimension_contracts" in publication_contract_source
    assert "packages.pipelines.composition.publication_contract_inputs" in contract_routes_source
    assert "HOUSEHOLD_PUBLICATION_CONTRACT_REGISTRATIONS" in contract_routes_source
    assert "packages.pipelines.composition.publication_contract_inputs" in assistant_routes_source
    assert "CURRENT_DIMENSION_CONTRACTS" in composition_current_dimension_source
    assert not (
        ROOT / "packages" / "pipelines" / "household_current_dimension_contracts.py"
    ).exists()


def test_source_freshness_evaluator_is_promoted_to_platform() -> None:
    platform_freshness_source = (ROOT / "packages" / "platform" / "source_freshness.py").read_text()

    assert not (ROOT / "packages" / "domains" / "finance" / "freshness.py").exists()
    assert "def evaluate_source_freshness(" in platform_freshness_source


# ---------------------------------------------------------------------------
# Auth policy matrix tests (ADR §14)
# ---------------------------------------------------------------------------


def _iter_api_route_method_paths() -> set[tuple[str, str]]:
    route_dir = ROOT / "apps" / "api" / "routes"
    discovered: set[tuple[str, str]] = set()
    method_names = {"get", "post", "put", "patch", "delete", "options", "head"}
    for module_path in route_dir.glob("*.py"):
        if module_path.name.startswith("__"):
            continue
        tree = ast.parse(module_path.read_text(), filename=str(module_path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            method_name = node.func.attr.lower()
            if method_name not in method_names:
                continue
            if not node.args:
                continue
            first_arg = node.args[0]
            if not isinstance(first_arg, ast.Constant) or not isinstance(first_arg.value, str):
                continue
            path = first_arg.value
            if not path.startswith("/"):
                continue
            discovered.add((path, method_name.upper()))
    return discovered


def test_request_auth_policy_covers_all_non_public_api_routes() -> None:
    from apps.api.auth_policies import API_ROUTE_AUTHORIZATION_LOOKUP

    public_routes = {
        ("/auth/login", "GET"),
        ("/auth/login", "POST"),
        ("/auth/logout", "POST"),
        ("/auth/callback", "GET"),
        ("/health", "GET"),
        ("/ready", "GET"),
        ("/metrics", "GET"),
    }
    uncovered: list[tuple[str, str]] = []
    for path, method in sorted(_iter_api_route_method_paths()):
        if (path, method) in public_routes:
            continue
        if API_ROUTE_AUTHORIZATION_LOOKUP.required_role_for_request(path, method) is None:
            uncovered.append((method, path))
    assert uncovered == [], (
        "Every non-public API route must have a request-aware auth role mapping. "
        f"Uncovered routes: {uncovered}"
    )


def test_request_permission_and_scope_policy_covers_protected_api_routes() -> None:
    from apps.api.auth_policies import API_ROUTE_AUTHORIZATION_LOOKUP

    public_routes = {
        ("/auth/login", "GET"),
        ("/auth/login", "POST"),
        ("/auth/logout", "POST"),
        ("/auth/callback", "GET"),
        ("/health", "GET"),
        ("/ready", "GET"),
        ("/metrics", "GET"),
    }
    role_only_routes = {
        ("/auth/me", "GET"),
    }

    missing_permission: list[tuple[str, str]] = []
    missing_scope: list[tuple[str, str]] = []
    for path, method in sorted(_iter_api_route_method_paths()):
        route_key = (path, method)
        if route_key in public_routes or route_key in role_only_routes:
            continue
        if API_ROUTE_AUTHORIZATION_LOOKUP.required_permission_for_request(
            path,
            method=method,
        ) is None:
            missing_permission.append((method, path))
        if API_ROUTE_AUTHORIZATION_LOOKUP.required_service_token_scope_for_request(
            path,
            method,
        ) is None:
            missing_scope.append((method, path))

    assert missing_permission == [], (
        "Protected API routes must have request-aware permission mappings. "
        f"Missing: {missing_permission}"
    )
    assert missing_scope == [], (
        "Protected API routes must have service-token scope mappings. "
        f"Missing: {missing_scope}"
    )


@pytest.mark.parametrize(
    "path,expected_role",
    [
        # Public / unauthenticated paths
        ("/health", None),
        ("/ready", None),
        ("/metrics", None),
        ("/auth/login", None),
        ("/auth/logout", None),
        ("/auth/callback", None),
        # Reader paths
        ("/auth/me", "reader"),
        ("/runs", "reader"),
        ("/runs/abc-123", "reader"),
        ("/reports/cashflow", "reader"),
        ("/control/source-lineage", "reader"),
        ("/control/publication-audit", "reader"),
        ("/transformation-audit", "reader"),
        ("/api/briefing", "reader"),
        # Operator paths
        ("/ingest/account-transactions", "operator"),
        ("/api/ingest/ha-bridge/states", "operator"),
        ("/runs/abc-123/retry", "operator"),
        # Admin paths
        ("/auth/users", "admin"),
        ("/auth/service-tokens", "admin"),
        ("/control/auth-audit", "admin"),
        ("/config/sources", "admin"),
        ("/control/schedule-dispatches", "admin"),
        ("/extensions", "admin"),
        ("/sources", "admin"),
        ("/transformations/run", "admin"),
    ],
)
def test_auth_policy_role_requirement(path: str, expected_role: str | None) -> None:
    from apps.api.auth_policies import API_ROUTE_AUTHORIZATION_LOOKUP
    from packages.storage.auth_store import UserRole

    result = API_ROUTE_AUTHORIZATION_LOOKUP.required_role_for_path(path)
    if expected_role is None:
        assert result is None, (
            f"Path '{path}' should require no role, but got {result}"
        )
    else:
        assert result is not None, (
            f"Path '{path}' should require role '{expected_role}', but got None"
        )
        assert result == UserRole(expected_role), (
            f"Path '{path}' expected role '{expected_role}', got '{result}'"
        )


@pytest.mark.parametrize(
    "path,expected_scope",
    [
        # Public / unauthenticated paths
        ("/health", None),
        ("/ready", None),
        ("/metrics", None),
        ("/auth/login", None),
        ("/auth/logout", None),
        ("/auth/callback", None),
        # Ingest paths → ingest:write scope
        ("/ingest/account-transactions", "ingest:write"),
        ("/api/ingest/ha-bridge/states", "ha-bridge:ingest"),
        ("/runs/abc-123/retry", "ingest:write"),
        # Run / audit paths → runs:read scope
        ("/runs", "runs:read"),
        ("/runs/abc-123", "runs:read"),
        ("/control/source-lineage", "runs:read"),
        ("/control/publication-audit", "runs:read"),
        ("/transformation-audit", "runs:read"),
        # Reports → reports:read scope
        ("/reports/cashflow", "reports:read"),
        # Admin paths → admin:write scope
        ("/auth/users", "admin:write"),
        ("/auth/service-tokens", "admin:write"),
        ("/control/auth-audit", "admin:write"),
        ("/config/sources", "admin:write"),
        ("/extensions", "admin:write"),
    ],
)
def test_auth_policy_service_token_scope_requirement(
    path: str, expected_scope: str | None
) -> None:
    from apps.api.auth_policies import API_ROUTE_AUTHORIZATION_LOOKUP

    result = API_ROUTE_AUTHORIZATION_LOOKUP.required_service_token_scope_for_path(path)
    assert result == expected_scope, (
        f"Path '{path}' expected scope '{expected_scope}', got '{result}'"
    )


# ---------------------------------------------------------------------------
# Multi-pack builder contracts
# ---------------------------------------------------------------------------


def test_build_container_stores_all_registered_packs() -> None:
    """Container must expose a capability_packs tuple holding all registered packs."""
    container_source = (ROOT / "packages" / "platform" / "runtime" / "container.py").read_text()
    assert "capability_packs" in container_source
    assert "tuple[CapabilityPack" in container_source


def test_build_container_validates_cross_pack_publication_uniqueness() -> None:
    """Builder must reject duplicate publication keys across packs."""
    builder_source = (ROOT / "packages" / "platform" / "runtime" / "builder.py").read_text()
    # Cross-pack uniqueness check uses Counter or duplicate detection
    assert "duplicates" in builder_source
    assert "Publication keys owned by multiple" in builder_source


def test_both_entrypoints_register_builtin_packs() -> None:
    """Both API and worker entrypoints must use the canonical BUILTIN_CAPABILITY_PACKS list."""
    api_main = (ROOT / "apps" / "api" / "main.py").read_text()
    worker_runtime = (ROOT / "apps" / "worker" / "runtime.py").read_text()
    builtin_packs = (ROOT / "packages" / "pipelines" / "composition" / "builtin_packs.py").read_text()
    for source, label in ((api_main, "apps/api/main.py"), (worker_runtime, "apps/worker/runtime.py")):
        assert "BUILTIN_CAPABILITY_PACKS" in source, (
            f"{label} must import and use BUILTIN_CAPABILITY_PACKS "
            "from packages.pipelines.composition.builtin_packs"
        )
    # The canonical list must include all four domain packs
    for pack_name in ("FINANCE_PACK", "UTILITIES_PACK", "OVERVIEW_PACK", "HOMELAB_PACK"):
        assert pack_name in builtin_packs, (
            f"builtin_packs.py must declare {pack_name}"
        )


# ---------------------------------------------------------------------------
# Structural seam guards
# ---------------------------------------------------------------------------


def test_source_routes_is_coordinator_not_handler() -> None:
    source_routes_path = Path("apps/api/routes/source_routes.py")
    source = source_routes_path.read_text(encoding="utf-8")
    assert "@app.get" not in source, (
        "source_routes.py must be a coordinator — found @app.get, indicating direct route handlers"
    )
    assert "@app.post" not in source, (
        "source_routes.py must be a coordinator — found @app.post, indicating direct route handlers"
    )
    assert "@app.patch" not in source, (
        "source_routes.py must be a coordinator — found @app.patch, indicating direct route handlers"
    )
    assert "@app.delete" not in source, (
        "source_routes.py must be a coordinator — found @app.delete, indicating direct route handlers"
    )


def test_source_route_sub_modules_exist() -> None:
    expected = [
        Path("apps/api/routes/source_system_routes.py"),
        Path("apps/api/routes/source_contract_routes.py"),
        Path("apps/api/routes/source_mapping_routes.py"),
        Path("apps/api/routes/source_asset_routes.py"),
        Path("apps/api/routes/source_ingestion_routes.py"),
    ]
    for path in expected:
        assert path.exists(), f"Expected source route sub-module not found: {path}"


def test_sqlite_capability_matrix_documents_guaranteed_vs_best_effort_contract() -> None:
    content = (
        ROOT / "docs" / "architecture" / "sqlite-control-plane-capability-matrix.md"
    ).read_text()
    for term in [
        "Postgres",
        "SQLite",
        "Guaranteed",
        "Best-effort",
        "local bootstrap",
        "snapshot",
    ]:
        assert term in content, (
            "SQLite capability matrix must document guaranteed vs best-effort "
            f"support boundaries; missing {term!r}"
        )


# ---------------------------------------------------------------------------
# Migration file contracts
# ---------------------------------------------------------------------------


def test_migration_files_follow_naming_convention() -> None:
    """Migration files must be named NNNN_description.sql (4-digit zero-padded prefix)."""
    import re

    pattern = re.compile(r"^\d{4}_[a-z0-9_]+\.sql$")
    for migrations_dir in (
        ROOT / "migrations" / "sqlite",
        ROOT / "migrations" / "postgres",
        ROOT / "migrations" / "postgres_run_metadata",
    ):
        assert migrations_dir.exists(), (
            f"{migrations_dir} directory not found — run the migration system setup"
        )
        for f in migrations_dir.glob("*.sql"):
            if f.name.startswith("."):
                continue
            assert pattern.match(f.name), (
                f"Migration file {f} does not follow naming convention NNNN_description.sql"
            )


def test_sqlite_migration_versions_do_not_get_ahead_of_postgres() -> None:
    """Postgres is canonical; SQLite versions may lag but must not lead."""
    sqlite_versions = {
        f.stem.split("_")[0]
        for f in (ROOT / "migrations" / "sqlite").glob("*.sql")
    }
    postgres_versions = {
        f.stem.split("_")[0]
        for f in (ROOT / "migrations" / "postgres").glob("*.sql")
    }
    assert sqlite_versions.issubset(postgres_versions), (
        "SQLite migration versions must be a subset of canonical Postgres versions. "
        f"sqlite={sqlite_versions}, postgres={postgres_versions}."
    )


def test_shared_auth_is_compatibility_shim() -> None:
    shared_auth_path = Path("packages/shared/auth.py")
    lines = shared_auth_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) < 100, (
        f"packages/shared/auth.py should be a ~50-line compatibility shim, got {len(lines)} lines"
    )


def test_platform_auth_modules_exist() -> None:
    expected = [
        Path("packages/platform/auth/session_manager.py"),
        Path("packages/platform/auth/oidc_provider.py"),
        Path("packages/platform/auth/crypto.py"),
        Path("packages/platform/auth/role_hierarchy.py"),
        Path("packages/platform/auth/serialization.py"),
        Path("packages/platform/auth/configuration.py"),
    ]
    for path in expected:
        assert path.exists(), f"Expected platform auth module not found: {path}"


def test_ingest_and_run_routes_delegate_orchestration_to_use_case_layer() -> None:
    """Surface routes must not contain ingest+promote pipeline sequencing inline.

    After the thin-transform-facade seam work, ingest_routes.py and run_routes.py
    delegate all ingest→promote→publish orchestration to packages/application/use_cases/.
    This test guards the boundary so future edits don't silently bypass the seam.
    """
    ingest_imports = _import_names(ROOT / "apps" / "api" / "routes" / "ingest_routes.py")
    run_imports = _import_names(ROOT / "apps" / "api" / "routes" / "run_routes.py")
    ingest_source = (ROOT / "apps" / "api" / "routes" / "ingest_routes.py").read_text()
    run_source = (ROOT / "apps" / "api" / "routes" / "run_routes.py").read_text()

    # Routes must delegate to the use-case layer.
    assert "packages.application.use_cases.source_ingestion" in ingest_imports
    assert "packages.application.use_cases.run_management" in run_imports

    # Routes must not re-import the old direct promotion helper (seam is use_cases.source_ingestion).
    assert "packages.application.use_cases.ingest_promotion" not in ingest_imports
    assert "packages.application.use_cases.ingest_promotion" not in run_imports

    # Routes must not contain inline ingest+promote sequencing.
    assert "promote_and_publish_" not in ingest_source
    assert "promote_and_publish_" not in run_source
    assert ".ingest_bytes(" not in ingest_source
    assert ".ingest_bytes(" not in run_source


def test_scenario_routes_delegate_to_use_case_layer() -> None:
    """scenario_routes.py must not call TransformationService scenario methods directly.

    After the semantic-seam-forge seam work, scenario_routes.py delegates all
    scenario orchestration to packages/application/use_cases/scenario_management.
    This test guards the boundary so future edits don't silently bypass the seam.
    """
    scenario_imports = _import_names(ROOT / "apps" / "api" / "routes" / "scenario_routes.py")
    scenario_source = (ROOT / "apps" / "api" / "routes" / "scenario_routes.py").read_text()

    # Route must import from the use-case layer.
    assert "packages.application.use_cases.scenario_management" in scenario_imports

    # Route must not call TransformationService scenario methods directly.
    assert "svc.create_loan_what_if_scenario(" not in scenario_source
    assert "svc.create_income_change_scenario(" not in scenario_source
    assert "svc.create_expense_shock_scenario(" not in scenario_source
    assert "svc.create_tariff_shock_scenario(" not in scenario_source
    assert "svc.create_homelab_cost_benefit_scenario(" not in scenario_source
    assert "svc.get_homelab_cost_benefit_comparison(" not in scenario_source
    assert "svc.get_income_scenario_comparison(" not in scenario_source
    assert "svc.archive_scenario(" not in scenario_source
    assert "svc.archive_scenario_compare_set(" not in scenario_source
    assert "svc.restore_scenario_compare_set(" not in scenario_source
    assert "svc.create_scenario(" not in scenario_source
    assert ".get_scenario_view(" not in scenario_source


def _get_route_handlers(path: Path) -> dict[str, ast.AsyncFunctionDef | ast.FunctionDef]:
    """Return route handlers decorated with ``@app.get(...)`` keyed by route path."""
    tree = ast.parse(path.read_text(), filename=str(path))
    handlers: dict[str, ast.AsyncFunctionDef | ast.FunctionDef] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.AsyncFunctionDef, ast.FunctionDef)):
            continue
        for decorator in node.decorator_list:
            if (
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and decorator.func.attr == "get"
                and decorator.args
                and isinstance(decorator.args[0], ast.Constant)
            ):
                handlers[str(decorator.args[0].value)] = node
    return handlers


@pytest.mark.parametrize(
    ("route_module", "transformation_accessors"),
    [
        ("category_routes.py", {"_ts", "transformation_service"}),
        ("scenario_routes.py", {"_svc", "transformation_service"}),
    ],
)
def test_category_and_scenario_read_routes_use_reporting_layer(
    route_module: str, transformation_accessors: set[str]
) -> None:
    """GET handlers must read through ReportingService, not the TransformationService.

    Writes and control operations (category creation, scenario create/archive)
    may still use the transformation service.
    """
    handlers = _get_route_handlers(ROOT / "apps" / "api" / "routes" / route_module)
    assert handlers, f"no GET handlers found in {route_module}"
    offenders: dict[str, list[str]] = {}
    for route_path, handler in handlers.items():
        names = {node.id for node in ast.walk(handler) if isinstance(node, ast.Name)}
        leaked = sorted(names & transformation_accessors)
        if leaked:
            offenders[route_path] = leaked
        assert "_reporting" in names, f"{route_module} GET {route_path} must read via _reporting()"
    assert not offenders, (
        f"{route_module} GET handlers must not read from the transformation layer: {offenders}"
    )


def test_scenario_read_use_cases_take_reporting_service() -> None:
    source = (
        ROOT / "packages" / "application" / "use_cases" / "scenario_management.py"
    ).read_text()
    tree = ast.parse(source)
    read_functions = {
        "list_scenarios",
        "get_scenario",
        "get_scenario_assumptions",
        "load_scenario_comparison",
        "load_scenario_cashflow",
        "list_compare_sets",
    }
    annotations = {
        node.name: ast.unparse(node.args.args[0].annotation)
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in read_functions
        and node.args.args[0].annotation is not None
    }
    assert set(annotations) == read_functions
    assert all("ReportingService" in value for value in annotations.values()), annotations


def test_scenario_types_dispatch_through_registry_not_facade_methods() -> None:
    """Scenario-type logic is owned by domain packs and dispatched by the registry.

    Adding a scenario type must register a handler, not add a facade method or
    a ``scenario_type`` branch in the use-case layer (sprint #512 item #1880).
    """
    from packages.pipelines.scenario_registry import get_default_scenario_registry
    from packages.pipelines.transformation_service import TransformationService

    scenario_types = get_default_scenario_registry().scenario_types()
    assert scenario_types
    facade_methods = [name for name in dir(TransformationService) if not name.startswith("__")]
    leaked = sorted(
        name
        for name in facade_methods
        for scenario_type in scenario_types
        if scenario_type in name or scenario_type.split("_", 1)[0] + "_scenario" in name
    )
    assert leaked == [], f"scenario-type methods on TransformationService: {leaked}"

    registry_imports = _import_names(ROOT / "packages" / "pipelines" / "scenario_registry.py")
    assert not any(name.startswith("packages.domains.") for name in registry_imports)

    use_case_path = ROOT / "packages" / "application" / "use_cases" / "scenario_management.py"
    tree = ast.parse(use_case_path.read_text())
    branches = [
        ast.unparse(node)
        for node in ast.walk(tree)
        if isinstance(node, ast.Compare) and "scenario_type" in ast.unparse(node)
    ]
    assert branches == [], f"scenario_management must not branch on scenario_type: {branches}"
