import createClient, { type MaybeOptionalInit } from "openapi-fetch";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { almanacFailure } from "./almanac/read";
import { noteUnpublished, unpublishedPublication } from "./unpublished";

import type {
  ErrorResponseJSON,
  HttpMethod,
  OperationRequestBodyContent,
  PathsWithMethod,
  RequiredKeysOf,
  SuccessResponseJSON
} from "openapi-typescript-helpers";

import type { components, operations, paths } from "../generated/api";

const API_BASE_URL =
  process.env.HOMELAB_ANALYTICS_API_BASE_URL || "http://127.0.0.1:8080";
const CSRF_COOKIE_NAME = "homelab_analytics_csrf";

type GetApiPath = PathsWithMethod<paths, "get">;
type ApiMethod = HttpMethod;
type ApiPathForMethod<Method extends ApiMethod> = PathsWithMethod<paths, Method>;
type OperationForMethodPath<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = NonNullable<paths[Path][Method]>;
type GetOperationIdByPath = {
  "/auth/me": "auth_me_auth_me_get";
  "/runs": "list_runs_runs_get";
  "/runs/changes": "list_import_changes_runs_changes_get";
  "/runs/{run_id}": "get_run_runs__run_id__get";
  "/reports/household-overview": "get_household_overview_reports_household_overview_get";
  "/reports/domain-cards": "get_domain_cards_reports_domain_cards_get";
  "/reports/cashflow-map": "get_cashflow_map_reports_cashflow_map_get";
  "/reports/spend-heatmap": "get_spend_heatmap_reports_spend_heatmap_get";
  "/reports/attention-items": "get_attention_items_reports_attention_items_get";
  "/reports/recent-changes": "get_recent_changes_reports_recent_changes_get";
  "/reports/spend-by-category-monthly": "get_spend_by_category_monthly_reports_spend_by_category_monthly_get";
  "/reports/recent-large-transactions": "get_recent_large_transactions_reports_recent_large_transactions_get";
  "/reports/account-balance-trend": "get_account_balance_trend_reports_account_balance_trend_get";
  "/reports/transaction-anomalies": "get_transaction_anomalies_reports_transaction_anomalies_get";
  "/reports/upcoming-fixed-costs": "get_upcoming_fixed_costs_reports_upcoming_fixed_costs_get";
  "/reports/utility-cost-trend": "get_utility_cost_trend_reports_utility_cost_trend_get";
  "/reports/utility-cost-summary": "get_utility_cost_summary_reports_utility_cost_summary_get";
  "/reports/usage-vs-price": "get_usage_vs_price_reports_usage_vs_price_get";
  "/reports/contract-review-candidates": "get_contract_review_candidates_reports_contract_review_candidates_get";
  "/reports/contract-renewal-watchlist": "get_contract_renewal_watchlist_reports_contract_renewal_watchlist_get";
  "/reports/subscription-summary": "get_subscription_summary_reports_subscription_summary_get";
  "/reports/current-dimensions/{dimension_name}": "get_current_dimension_report_reports_current_dimensions__dimension_name__get";
  "/reports/monthly-cashflow": "get_monthly_cashflow_reports_monthly_cashflow_get";
  "/reports/almanac/month": "get_almanac_month_reports_almanac_month_get";
  "/reports/almanac/day": "get_almanac_day_reports_almanac_day_get";
  "/contracts/publications": "list_publication_contracts_contracts_publications_get";
  "/contracts/publications/{publication_key}": "get_publication_contract_contracts_publications__publication_key__get";
  "/contracts/ui-descriptors": "list_ui_descriptors_contracts_ui_descriptors_get";
  "/config/source-systems": "list_source_systems_config_source_systems_get";
  "/config/dataset-contracts": "list_dataset_contracts_config_dataset_contracts_get";
  "/config/dataset-contracts/{dataset_contract_id}/diff": "get_dataset_contract_diff_config_dataset_contracts__dataset_contract_id__diff_get";
  "/config/column-mappings": "list_column_mappings_config_column_mappings_get";
  "/config/column-mappings/{column_mapping_id}/diff": "get_column_mapping_diff_config_column_mappings__column_mapping_id__diff_get";
  "/config/transformation-handlers": "list_transformation_handlers_config_transformation_handlers_get";
  "/config/publication-keys": "list_publication_keys_config_publication_keys_get";
  "/config/extension-registry-sources": "list_extension_registry_sources_config_extension_registry_sources_get";
  "/config/extension-registry-revisions": "list_extension_registry_revisions_config_extension_registry_revisions_get";
  "/config/extension-registry-activations": "list_extension_registry_activations_config_extension_registry_activations_get";
  "/functions": "list_functions_functions_get";
  "/api/ha/entities": "get_ha_entities_api_ha_entities_get";
  "/api/ha/entities/{entity_id}/history": "get_ha_entity_history_api_ha_entities__entity_id__history_get";
  "/api/ha/bridge/status": "get_bridge_status_api_ha_bridge_status_get";
  "/api/ha/mqtt/status": "get_mqtt_status_api_ha_mqtt_status_get";
  "/api/ha/policies": "get_policies_api_ha_policies_get";
  "/control/policies": "list_policies_control_policies_get";
  "/control/decisions": "list_decisions_control_decisions_get";
  "/control/decisions/definitions/{decision_key}/subjects": "list_decision_subject_evidence_control_decisions_definitions__decision_key__subjects_get";
  "/control/decisions/reviews": "list_decision_reviews_control_decisions_reviews_get";
  "/reports/battery-plan-outcome": "get_battery_plan_outcome_reports_battery_plan_outcome_get";
  "/control/policies/referenceable-publications": "list_referenceable_publications_control_policies_referenceable_publications_get";
  "/api/ha/actions": "get_actions_api_ha_actions_get";
  "/api/ha/actions/status": "get_actions_status_api_ha_actions_status_get";
  "/api/ha/actions/proposals": "get_action_proposals_api_ha_actions_proposals_get";
  "/api/actions/proposals": "list_action_proposals_api_actions_proposals_get";
  "/api/actions/proposals/{action_id}/review": "review_action_proposal_api_actions_proposals__action_id__review_get";
  "/api/agent/catalog": "get_agent_tool_catalog_api_agent_catalog_get";
  "/api/agent/principals": "get_agent_principals_api_agent_principals_get";
  "/api/homelab/services": "get_service_health_api_homelab_services_get";
  "/api/homelab/workloads": "get_workload_cost_7d_api_homelab_workloads_get";
  "/api/wallboard/services": "get_wallboard_services_api_wallboard_services_get";
  "/api/wallboard/devices": "get_wallboard_devices_api_wallboard_devices_get";
  "/api/wallboard/events": "get_wallboard_events_api_wallboard_events_get";
  "/api/wallboard/power": "get_wallboard_power_api_wallboard_power_get";
  "/config/transformation-packages": "list_transformation_packages_config_transformation_packages_get";
  "/config/publication-definitions": "list_publication_definitions_config_publication_definitions_get";
  "/config/source-assets": "list_source_assets_config_source_assets_get";
  "/config/ingestion-definitions": "list_ingestion_definitions_config_ingestion_definitions_get";
  "/config/execution-schedules": "list_execution_schedules_config_execution_schedules_get";
  "/auth/users": "list_auth_users_auth_users_get";
  "/auth/service-tokens": "list_service_tokens_auth_service_tokens_get";
  "/control/auth-audit": "list_auth_audit_control_auth_audit_get";
  "/control/source-lineage": "get_source_lineage_control_source_lineage_get";
  "/control/publication-audit": "get_publication_audit_control_publication_audit_get";
  "/control/confidence": "get_confidence_control_confidence_get";
  "/control/confidence/{publication_key}": "get_confidence_detail_control_confidence__publication_key__get";
  "/control/schedule-dispatches": "list_schedule_dispatches_control_schedule_dispatches_get";
  "/control/schedule-dispatches/{dispatch_id}": "get_schedule_dispatch_control_schedule_dispatches__dispatch_id__get";
  "/control/operational-summary": "get_operational_summary_control_operational_summary_get";
  "/control/terminal/commands": "list_terminal_commands_control_terminal_commands_get";
  "/control/source-freshness": "get_source_freshness_control_source_freshness_get";
  "/control/operating-horizon": "get_operating_horizon_control_operating_horizon_get";
  "/transformation-audit": "get_transformation_audit_transformation_audit_get";
  "/reports/budget-variance": "get_budget_variance_reports_budget_variance_get";
  "/reports/budget-envelopes": "get_budget_envelopes_reports_budget_envelopes_get";
  "/reports/budget-progress": "get_budget_progress_reports_budget_progress_get";
  "/reports/loan-overview": "get_loan_overview_reports_loan_overview_get";
  "/reports/loan-schedule/{loan_id}": "get_loan_schedule_reports_loan_schedule__loan_id__get";
  "/reports/loan-variance": "get_loan_variance_reports_loan_variance_get";
  "/reports/household-cost-model": "get_household_cost_model_reports_household_cost_model_get";
  "/reports/cost-trend": "get_cost_trend_reports_cost_trend_get";
  "/reports/affordability-ratios": "get_affordability_ratios_reports_affordability_ratios_get";
  "/reports/homelab-roi": "get_homelab_roi_reports_homelab_roi_get";
  "/reports/recurring-cost-baseline": "get_recurring_cost_baseline_reports_recurring_cost_baseline_get";
  "/api/scenarios": "list_scenarios_route_api_scenarios_get";
  "/api/scenarios/compare-sets": "list_scenario_compare_sets_route_api_scenarios_compare_sets_get";
  "/api/scenarios/{scenario_id}": "get_scenario_metadata_api_scenarios__scenario_id__get";
  "/api/scenarios/{scenario_id}/comparison": "get_scenario_comparison_api_scenarios__scenario_id__comparison_get";
  "/api/scenarios/{scenario_id}/cashflow": "get_income_scenario_cashflow_api_scenarios__scenario_id__cashflow_get";
  "/api/briefing": "get_briefing_api_briefing_get";
  "/api/lineage/publication/{publication_key}": "get_publication_lineage_api_lineage_publication__publication_key__get";
  "/control/packs": "list_pack_catalog_control_packs_get";
  "/control/packs/history": "list_pack_history_control_packs_history_get";
};
type TypedGetApiPath = keyof GetOperationIdByPath & GetApiPath;
type GetOperationId<Path extends TypedGetApiPath> = GetOperationIdByPath[Path];
type GetOperation<Path extends TypedGetApiPath> = operations[GetOperationId<Path>];
type JsonResponseForPath<Path extends TypedGetApiPath> =
  | SuccessResponseJSON<GetOperation<Path>>
  | null;
export type RequestBodyForMethodPath<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = OperationRequestBodyContent<OperationForMethodPath<Method, Path>>;
export type JsonSuccessResponseForMethodPath<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = SuccessResponseJSON<OperationForMethodPath<Method, Path>> | null;
export type JsonErrorResponseForMethodPath<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = ErrorResponseJSON<OperationForMethodPath<Method, Path>> | null;
type ParametersForPath<Path extends TypedGetApiPath> = GetOperation<Path> extends {
  parameters: infer Parameters;
}
  ? Parameters
  : never;
type BackendGetInit<Path extends TypedGetApiPath> = MaybeOptionalInit<paths[Path], "get">;
type BackendOperationInit<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = MaybeOptionalInit<paths[Path], Method>;
type BackendOperationRequestInit<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = Omit<
  NonNullable<BackendOperationInit<Method, Path>>,
  "baseUrl" | "bodySerializer" | "fetch" | "headers" | "parseAs" | "querySerializer"
> & {
  cookieHeader?: string;
  headers?: HeadersInit;
};
type BackendGetArguments<Path extends TypedGetApiPath> = RequiredKeysOf<
  BackendGetInit<Path>
> extends never
  ? [(BackendGetInit<Path> & Record<string, unknown>)?]
  : [BackendGetInit<Path> & Record<string, unknown>];
type BackendOperationArguments<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = RequiredKeysOf<BackendOperationInit<Method, Path>> extends never
  ? [(BackendOperationRequestInit<Method, Path> & Record<string, unknown>)?]
  : [BackendOperationRequestInit<Method, Path> & Record<string, unknown>];
type QueryParamsForPath<Path extends TypedGetApiPath> = ParametersForPath<Path> extends {
  query?: infer Query;
}
  ? Query
  : never;
type PathParamsForPath<Path extends TypedGetApiPath> = ParametersForPath<Path> extends {
  path: infer PathParams;
}
  ? PathParams
  : never;
type QueryValue<
  Path extends TypedGetApiPath,
  Key extends keyof QueryParamsForPath<Path>
> = QueryParamsForPath<Path>[Key];
type PathValue<
  Path extends TypedGetApiPath,
  Key extends keyof PathParamsForPath<Path>
> = PathParamsForPath<Path>[Key];
type ResponseField<Response, Field extends string> = Response extends Record<Field, infer Value>
  ? Value
  : unknown;
type PresentResponseField<Response, Field extends string> = Exclude<
  ResponseField<Response, Field>,
  null | undefined
>;
type ResponseArrayField<Response, Field extends string> =
  PresentResponseField<Response, Field> extends ReadonlyArray<unknown>
    ? PresentResponseField<Response, Field>
    : unknown[];
type DefinedValues<T extends Record<string, unknown>> = {
  [Key in keyof T as Exclude<T[Key], undefined> extends never ? never : Key]?: Exclude<
    T[Key],
    undefined
  >;
};
type RawBackendRequestOptions = {
  method?: string;
  headers?: HeadersInit;
  body?: BodyInit | null;
  cookieHeader?: string;
  contentType?: string;
};
type BackendJsonRequestResult<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
> = {
  response: Response;
  data: JsonSuccessResponseForMethodPath<Method, Path>;
  error: JsonErrorResponseForMethodPath<Method, Path>;
};

export function getApiBaseUrl() {
  return API_BASE_URL.replace(/\/$/, "");
}

function getCookieValue(cookieHeader: string, name: string) {
  return (cookieHeader || "")
    .split(";")
    .map((part) => part.trim())
    .filter(Boolean)
    .map((part) => {
      const separator = part.indexOf("=");
      if (separator === -1) {
        return [part, ""];
      }
      return [part.slice(0, separator), part.slice(separator + 1)];
    })
    .find(([cookieName]) => cookieName === name)?.[1];
}

function createBackendFetch(
  cookieHeader: string = "",
  headers: HeadersInit = {}
) {
  return async (input: RequestInfo | URL, init?: RequestInit) => {
    const outboundHeaders = new Headers(init?.headers || headers);
    const currentCookies = cookieHeader || (await cookies()).toString();
    if (currentCookies) {
      outboundHeaders.set("cookie", currentCookies);
    }
    if (!["GET", "HEAD", "OPTIONS"].includes(String(init?.method || "GET").toUpperCase())) {
      const csrfToken = getCookieValue(currentCookies, CSRF_COOKIE_NAME);
      if (csrfToken) {
        outboundHeaders.set("x-csrf-token", csrfToken);
      }
    }
    return fetch(input, {
      ...init,
      cache: "no-store",
      headers: outboundHeaders,
      redirect: "manual"
    });
  };
}

function createBackendClient(
  cookieHeader: string = "",
  headers: HeadersInit = {}
) {
  return createClient<paths, "application/json">({
    baseUrl: getApiBaseUrl(),
    fetch: createBackendFetch(cookieHeader, headers)
  });
}

function buildQueryString(query?: Record<string, unknown>) {
  if (!query) {
    return "";
  }
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value == null) {
      continue;
    }
    if (Array.isArray(value)) {
      for (const item of value) {
        if (item != null) {
          searchParams.append(key, String(item));
        }
      }
      continue;
    }
    searchParams.append(key, String(value));
  }
  const queryString = searchParams.toString();
  return queryString ? `?${queryString}` : "";
}

function buildOperationPath(
  pathTemplate: string,
  params?: {
    path?: Record<string, unknown>;
    query?: Record<string, unknown>;
  }
) {
  const resolvedPath = pathTemplate.replace(/\{([^}]+)\}/g, (_, key: string) => {
    const value = params?.path?.[key];
    if (value == null) {
      throw new Error(`Missing path parameter "${key}" for ${pathTemplate}`);
    }
    return encodeURIComponent(String(value));
  });
  return `${resolvedPath}${buildQueryString(params?.query)}`;
}

function isBodyInitValue(body: unknown): body is BodyInit {
  return (
    typeof body === "string" ||
    body instanceof FormData ||
    body instanceof URLSearchParams ||
    body instanceof Blob ||
    body instanceof ArrayBuffer ||
    ArrayBuffer.isView(body)
  );
}

export async function backendRequest(
  path: string,
  options?: RawBackendRequestOptions
): Promise<Response>;
export async function backendRequest<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
>(
  method: Method,
  path: Path,
  ...args: BackendOperationArguments<Method, Path>
): Promise<Response>;
export async function backendRequest<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
>(
  first: string,
  second?: string | RawBackendRequestOptions,
  ...rest: unknown[]
): Promise<Response> {
  if (typeof second === "string") {
    const method = first as Method;
    const path = second as Path;
    const {
      cookieHeader = "",
      headers = {},
      body,
      params,
      ...requestInit
    } = (rest[0] ?? {}) as BackendOperationRequestInit<Method, Path>;
    const outboundHeaders = new Headers(headers);
    let requestBody: BodyInit | null | undefined;
    if (body !== undefined) {
      if (isBodyInitValue(body)) {
        requestBody = body;
      } else {
        requestBody = JSON.stringify(body);
        if (!outboundHeaders.has("content-type")) {
          outboundHeaders.set("content-type", "application/json");
        }
      }
    }
    const backendFetch = createBackendFetch(cookieHeader, outboundHeaders);
    const fetchInit: RequestInit = {
      ...(requestInit as RequestInit),
      method: method.toUpperCase()
    };
    if (requestBody !== undefined) {
      fetchInit.body = requestBody;
    }
    return backendFetch(`${getApiBaseUrl()}${buildOperationPath(path, params)}`, fetchInit);
  }

  return rawBackendRequest(first, second as RawBackendRequestOptions | undefined);
}

async function rawBackendRequest(
  path: string,
  {
    method = "GET",
    headers = {},
    body,
    cookieHeader,
    contentType
  }: RawBackendRequestOptions = {}
) {
  const outboundHeaders = new Headers(headers);
  const currentCookies = cookieHeader ?? (await cookies()).toString();
  if (currentCookies) {
    outboundHeaders.set("cookie", currentCookies);
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method.toUpperCase())) {
    const csrfToken = getCookieValue(currentCookies, CSRF_COOKIE_NAME);
    if (csrfToken) {
      outboundHeaders.set("x-csrf-token", csrfToken);
    }
  }
  if (contentType && !outboundHeaders.has("content-type")) {
    outboundHeaders.set("content-type", contentType);
  }
  const requestInit: RequestInit = {
    method,
    headers: outboundHeaders,
    cache: "no-store",
    redirect: "manual"
  };
  if (body !== undefined) {
    requestInit.body = body;
  }
  return fetch(`${getApiBaseUrl()}${path}`, requestInit);
}

export async function backendJsonRequest<
  Method extends ApiMethod,
  Path extends ApiPathForMethod<Method>
>(
  method: Method,
  path: Path,
  ...args: BackendOperationArguments<Method, Path>
): Promise<BackendJsonRequestResult<Method, Path>> {
  const {
    cookieHeader = "",
    headers = {},
    ...requestInit
  } = (args[0] ?? {}) as BackendOperationRequestInit<Method, Path>;
  const response = await backendRequest(method, path, {
    ...(requestInit as BackendOperationRequestInit<Method, Path>),
    cookieHeader,
    headers
  });
  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (response.ok) {
    return {
      response,
      data: payload as JsonSuccessResponseForMethodPath<Method, Path>,
      error: null
    };
  }

  return {
    response,
    data: null,
    error: payload as JsonErrorResponseForMethodPath<Method, Path>
  };
}

export function copyBackendSetCookies(sourceResponse: Response, targetHeaders: Headers) {
  const getSetCookie = sourceResponse.headers.getSetCookie?.bind(sourceResponse.headers);
  const cookieValues = getSetCookie
    ? getSetCookie()
    : [sourceResponse.headers.get("set-cookie")].filter(
        (value): value is string => Boolean(value)
      );
  for (const cookieValue of cookieValues) {
    targetHeaders.append("set-cookie", cookieValue);
  }
}

function getResponseField<Response, Field extends string>(
  response: Response,
  field: Field
): ResponseField<Response, Field> {
  if (response && typeof response === "object") {
    return (response as Record<string, unknown>)[field] as ResponseField<Response, Field>;
  }
  return undefined as ResponseField<Response, Field>;
}

function getResponseFieldOrFallback<Response, Field extends string, Fallback>(
  response: Response,
  field: Field,
  fallback: Fallback
): PresentResponseField<Response, Field> | Fallback {
  const value = getResponseField(response, field);
  return value == null ? fallback : (value as PresentResponseField<Response, Field>);
}

function getResponseArray<Response, Field extends string>(
  response: Response,
  field: Field
): ResponseArrayField<Response, Field> {
  const value = getResponseField(response, field);
  return Array.isArray(value)
    ? (value as ResponseArrayField<Response, Field>)
    : ([] as ResponseArrayField<Response, Field>);
}

function definedValues<T extends Record<string, unknown>>(values: T): DefinedValues<T> {
  return Object.fromEntries(
    Object.entries(values).filter(([, value]) => value !== undefined && value !== "")
  ) as DefinedValues<T>;
}

async function backendGet<Path extends TypedGetApiPath>(
  path: Path,
  ...args: BackendGetArguments<Path>
): Promise<JsonResponseForPath<Path>> {
  const client = createBackendClient();
  const response = await client.GET(path, ...args);
  if (response.response.status === 401) {
    redirect("/login");
  }
  if (!response.response.ok) {
    // Nothing published yet is an empty page, not a failure. Any other 404,
    // and a publication that went missing (503), still fail.
    const publication = unpublishedPublication(response.response.status, response.error);
    if (publication !== null) {
      noteUnpublished(publication);
      return { rows: [] } as unknown as JsonResponseForPath<Path>;
    }
    throw new Error(`Backend request failed for ${path}: ${response.response.status}`);
  }
  if (response.data === undefined) {
    throw new Error(`Backend request returned no JSON body for ${path}`);
  }
  return response.data as JsonResponseForPath<Path>;
}

export async function getCurrentUser() {
  const payload = await backendGet("/auth/me");
  return getResponseField(payload, "user");
}

type RunsPageOptions = {
  dataset?: QueryValue<"/runs", "dataset">;
  status?: QueryValue<"/runs", "status">;
  fromDate?: QueryValue<"/runs", "from_date">;
  toDate?: QueryValue<"/runs", "to_date">;
  limit?: QueryValue<"/runs", "limit">;
  offset?: QueryValue<"/runs", "offset">;
};

export async function getRuns(limit: QueryValue<"/runs", "limit"> = 8) {
  const payload = await backendGet("/runs", { params: { query: { limit } } });
  return getResponseArray(payload, "runs");
}

export async function getRunsPage({
  dataset,
  status,
  fromDate,
  toDate,
  limit = 50,
  offset = 0
}: RunsPageOptions = {}) {
  return backendGet("/runs", {
    params: {
      query: definedValues({
        dataset,
        status,
        from_date: fromDate,
        to_date: toDate,
        limit,
        offset
      })
    }
  });
}

export async function getRun(runId: PathValue<"/runs/{run_id}", "run_id">) {
  const payload = await backendGet("/runs/{run_id}", {
    params: { path: { run_id: runId } }
  });
  // With the household clock to show its times on.
  const run = getResponseField(payload, "run");
  return run && { ...run, timezone: getResponseField(payload, "timezone") };
}

// The questions and answers about account numbers. A page is worth showing
// without them, so a failure is empty lists; Review says that it failed.
export async function getOwnAccounts() {
  const read = await backendJsonRequest("get", "/own-accounts", {
    cookieHeader: (await cookies()).toString()
  }).catch(() => null);
  const found = read?.response.ok ? read.data : null;
  return {
    questions: found?.questions ?? [],
    answers: found?.answers ?? [],
    failed: !found
  };
}

// The months "yes" would change, or null.
export async function getOwnAccountPreview(runId: string, rowNumber: number, accountId: string) {
  const { response, data } = await backendJsonRequest(
    "get",
    "/own-accounts/questions/{run_id}/{row_number}/preview",
    {
      cookieHeader: (await cookies()).toString(),
      params: {
        path: { run_id: runId, row_number: rowNumber },
        query: { account_id: accountId }
      }
    }
  );
  return response.ok && data ? data.months : null;
}

// Every change to a file, newest first, and the household clock to show it on.
export async function getImportHistory() {
  const payload = await backendGet("/runs/changes");
  return {
    entries: getResponseArray(payload, "entries"),
    timezone: getResponseField(payload, "timezone"),
    // The list stops at its newest entries; this counts them all.
    total: getResponseField(payload, "total")
  };
}

// The preview, or why the change would be refused.
export async function getImportChangePreview(runId: string, action: "take-back" | "bring-back") {
  const path =
    action === "take-back" ? "/runs/{run_id}/take-back" : "/runs/{run_id}/bring-back";
  const { response, data, error } = await backendJsonRequest("get", path, {
    cookieHeader: (await cookies()).toString(),
    params: { path: { run_id: runId } }
  });
  if (response.ok) {
    return { preview: data, refusal: null, blockedByRunId: null, blockedReason: null };
  }
  const detail = (error as { detail?: unknown } | null)?.detail;
  const blockedByRunId = (error as { blocked_by_run_id?: unknown } | null)?.blocked_by_run_id;
  const blockedReason = (error as { blocked_reason?: unknown } | null)?.blocked_reason;
  return {
    preview: null,
    refusal: typeof detail === "string" ? detail : "The figures could not be worked out now.",
    blockedByRunId: typeof blockedByRunId === "string" ? blockedByRunId : null,
    blockedReason: typeof blockedReason === "string" ? blockedReason : null
  };
}

// What a file shares with the others that count, or why that can't be told.
export async function getOverlap(runId: string) {
  const { response, data, error } = await backendJsonRequest("get", "/runs/{run_id}/overlap", {
    cookieHeader: (await cookies()).toString(),
    params: { path: { run_id: runId } }
  });
  const refused = (error || {}) as Record<string, unknown>;
  const text = (value: unknown) => (typeof value === "string" ? value : null);
  return {
    overlap: response.ok && data ? data : null,
    refusal: response.ok ? null : text(refused.detail) || "It could not be compared now. Try again.",
    blockedByRunId: text(refused.blocked_by_run_id),
    blockedReason: text(refused.blocked_reason)
  };
}

// Files that count and still have a question about a shared booking, and files
// that wait for an answer before anything of them counts.
export async function getOpenOverlaps() {
  const read = await backendJsonRequest("get", "/runs/overlaps", {
    cookieHeader: (await cookies()).toString()
  }).catch(() => null);
  return read?.response.ok && read.data ? read.data : { files: [], waiting: [], failed: true };
}

// What an update of the app counts differently, until somebody has seen it.
export async function getRecounts() {
  const read = await backendJsonRequest("get", "/runs/recounts", {
    cookieHeader: (await cookies()).toString()
  }).catch(() => null);
  return read?.response.ok && read.data?.recounts ? read.data.recounts : [];
}

// The import in the way of a refused one, if it can still be read.
export async function getBlockingRun(runId: string | null | undefined) {
  if (!runId) {
    return null;
  }
  try {
    return await getRun(runId);
  } catch {
    return null;
  }
}

// One overview row per currency; never summed or reduced to one.
export async function getHouseholdOverviewRows() {
  const payload = await backendGet("/reports/household-overview");
  return getResponseArray(payload, "rows");
}

// Scalar view for consumers that can only show one denomination: the single
// row, or null when there are none or several currencies (unavailable rather
// than an arbitrary pick). Use getHouseholdOverviewRows to show every group.
export async function getHouseholdOverview() {
  const rows = await getHouseholdOverviewRows();
  return (rows.length === 1 ? rows[0] : null) as (typeof rows)[number] | null;
}
type CashflowMapOptions = {
  month?: QueryValue<"/reports/cashflow-map", "month">;
  includeTransfers?: QueryValue<"/reports/cashflow-map", "include_transfers">;
};

export async function getCashflowMap({ month, includeTransfers }: CashflowMapOptions = {}) {
  return backendGet("/reports/cashflow-map", {
    params: {
      query: definedValues({
        month,
        include_transfers: includeTransfers
      })
    }
  });
}

type SpendHeatmapOptions = {
  window?: QueryValue<"/reports/spend-heatmap", "window">;
  asOf?: QueryValue<"/reports/spend-heatmap", "as_of">;
  // Select one denomination when the mart holds several; never converted.
  currency?: QueryValue<"/reports/spend-heatmap", "currency">;
};

// Day-of-week x hour spend matrix (7x24, household timezone) from the reporting mart
// mart_spend_by_weekday_hour; date-only bookings come back as `untimed`.
export async function getSpendHeatmap({ window = 28, asOf, currency }: SpendHeatmapOptions = {}) {
  return backendGet("/reports/spend-heatmap", {
    params: {
      query: definedValues({
        window,
        as_of: asOf,
        currency
      })
    }
  });
}

export async function getAttentionItems() {
  const payload = await backendGet("/reports/attention-items");
  return getResponseArray(payload, "rows");
}
const ATTENTION_RECORD_PATHS = {
  anomaly: "/reports/transaction-anomalies/records/{item_id}",
  contract_review: "/reports/contract-review-candidates/records/{item_id}",
  contract_renewal: "/reports/contract-renewal-watchlist/records/{item_id}",
  upcoming_cost: "/reports/upcoming-fixed-costs/records/{item_id}"
} as const;

type AttentionRecordStatus = "ok" | "not_found" | "denied" | "unavailable";

// The source rows behind one attention item. Every failure becomes a status:
// the page never receives a response body, status code or transport error.
export async function getAttentionRecord(
  kind: keyof typeof ATTENTION_RECORD_PATHS,
  itemId: unknown
): Promise<{ status: AttentionRecordStatus; rows: unknown[] }> {
  const failed = (status: AttentionRecordStatus) => ({ status, rows: [] });
  // "." and ".." would be resolved as path steps to a different endpoint.
  if (typeof itemId !== "string" || ["", ".", ".."].includes(itemId)) {
    return failed("not_found");
  }
  let result;
  try {
    result = await createBackendClient().GET(ATTENTION_RECORD_PATHS[kind], {
      params: { path: { item_id: itemId } }
    });
  } catch {
    return failed("unavailable");
  }
  const { status } = result.response;
  if (status === 401) {
    redirect("/login");
  }
  if (status === 403) return failed("denied");
  if (status === 404) return failed("not_found");
  const rows = getResponseArray(result.data, "rows");
  return result.response.ok && rows.length > 0 ? { status: "ok", rows } : failed("unavailable");
}

export async function getRecentChanges() {
  const payload = await backendGet("/reports/recent-changes");
  return getResponseArray(payload, "rows");
}
export async function getSpendByCategoryMonthly() {
  const payload = await backendGet("/reports/spend-by-category-monthly");
  return getResponseArray(payload, "rows");
}
export async function getRecentLargeTransactions() {
  const payload = await backendGet("/reports/recent-large-transactions");
  return getResponseArray(payload, "rows");
}
export async function getAccountBalanceTrend() {
  const payload = await backendGet("/reports/account-balance-trend");
  return getResponseArray(payload, "rows");
}
// Suggestions for the upload form. An empty or unreadable report suggests nothing
// and adds no "not published yet" notice to the upload page itself.
export async function getKnownAccounts(): Promise<string[]> {
  const client = createBackendClient();
  const response = await client.GET("/reports/account-balance-trend");
  const rows = (response.data?.rows ?? []) as Array<{ account_id?: unknown }>;
  return [...new Set(rows.map((row) => String(row.account_id ?? "")).filter(Boolean))].sort();
}
export async function getTransactionAnomalies() {
  const payload = await backendGet("/reports/transaction-anomalies");
  return getResponseArray(payload, "rows");
}
export async function getUpcomingFixedCosts() {
  const payload = await backendGet("/reports/upcoming-fixed-costs");
  return getResponseArray(payload, "rows");
}

// Read-only seven-day merge for the Operating Picture. The response carries
// start_date, the API-owned boundary every horizon cell follows.
export async function getOperatingHorizon() {
  return backendGet("/control/operating-horizon");
}
export async function getDomainCards() {
  const payload = await backendGet("/reports/domain-cards");
  return getResponseField(payload, "cards");
}

export async function getUtilityCostTrend(
  utilityType: QueryValue<"/reports/utility-cost-trend", "utility_type">
) {
  const payload = await backendGet("/reports/utility-cost-trend", {
    params: { query: definedValues({ utility_type: utilityType }) }
  });
  return getResponseArray(payload, "rows");
}

export async function getUtilityCostSummary(
  utilityType: QueryValue<"/reports/utility-cost-summary", "utility_type">,
  meterId: QueryValue<"/reports/utility-cost-summary", "meter_id">,
  fromPeriod: QueryValue<"/reports/utility-cost-summary", "from_period">,
  toPeriod: QueryValue<"/reports/utility-cost-summary", "to_period">
) {
  const payload = await backendGet("/reports/utility-cost-summary", {
    params: {
      query: definedValues({
        utility_type: utilityType,
        meter_id: meterId,
        from_period: fromPeriod,
        to_period: toPeriod
      })
    }
  });
  return getResponseArray(payload, "rows");
}

export async function getUsageVsPrice(
  utilityType: QueryValue<"/reports/usage-vs-price", "utility_type">
) {
  const payload = await backendGet("/reports/usage-vs-price", {
    params: { query: definedValues({ utility_type: utilityType }) }
  });
  return getResponseArray(payload, "rows");
}
export async function getContractReviewCandidates() {
  const payload = await backendGet("/reports/contract-review-candidates");
  return getResponseArray(payload, "rows");
}
export async function getContractRenewalWatchlist() {
  const payload = await backendGet("/reports/contract-renewal-watchlist");
  return getResponseArray(payload, "rows");
}
export async function getSubscriptionSummary() {
  const payload = await backendGet("/reports/subscription-summary");
  return getResponseArray(payload, "rows");
}
export async function getCategoryDimension() {
  const payload = await backendGet("/reports/current-dimensions/{dimension_name}", {
    params: { path: { dimension_name: "dim_category" } }
  });
  return getResponseArray(payload, "rows");
}

export async function getMonthlyCashflow() {
  const payload = await backendGet("/reports/monthly-cashflow");
  return getResponseArray(payload, "rows");
}

// The calendar. Its endpoints read nothing-published as nothing known.
// The calendar says why it has nothing, and is never shown empty instead.
export async function getAlmanacMonth(month?: string) {
  try {
    const { response, data, error } = await backendJsonRequest("get", "/reports/almanac/month", {
      cookieHeader: (await cookies()).toString(),
      params: { query: definedValues({ month }) }
    });
    if (response.ok && data) return { view: data, failed: null };
    if (response.status !== 401) {
      return { view: null, failed: almanacFailure(response.status, error) };
    }
  } catch {
    return { view: null, failed: "failed" as const };
  }
  redirect("/login");
}

export async function getAlmanacDay(date: string) {
  try {
    const { response, data, error } = await backendJsonRequest("get", "/reports/almanac/day", {
      cookieHeader: (await cookies()).toString(),
      params: { query: { date } }
    });
    if (response.ok && data) return { day: data, failed: null };
    if (response.status !== 401) {
      return { day: null, failed: almanacFailure(response.status, error) };
    }
  } catch {
    return { day: null, failed: "failed" as const };
  }
  redirect("/login");
}

export async function getPublicationContracts() {
  const payload = await backendGet("/contracts/publications");
  return getResponseArray(payload, "publication_contracts");
}

export async function getPublicationContract(
  publicationKey: PathValue<
    "/contracts/publications/{publication_key}",
    "publication_key"
  >
) {
  return backendGet("/contracts/publications/{publication_key}", {
    params: { path: { publication_key: publicationKey } }
  });
}

export async function getUiDescriptors() {
  const payload = await backendGet("/contracts/ui-descriptors");
  return getResponseArray(payload, "ui_descriptors");
}

export async function getSourceSystems() {
  const payload = await backendGet("/config/source-systems");
  return getResponseArray(payload, "source_systems");
}

export async function getDatasetContracts({ includeArchived = false } = {}) {
  const payload = await backendGet("/config/dataset-contracts", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "dataset_contracts");
}

export async function getDatasetContractDiff(
  leftId: PathValue<"/config/dataset-contracts/{dataset_contract_id}/diff", "dataset_contract_id">,
  rightId: QueryValue<"/config/dataset-contracts/{dataset_contract_id}/diff", "other_id">
) {
  const payload = await backendGet("/config/dataset-contracts/{dataset_contract_id}/diff", {
    params: {
      path: { dataset_contract_id: leftId },
      query: { other_id: rightId }
    }
  });
  return getResponseField(payload, "diff");
}

export async function getColumnMappings({ includeArchived = false } = {}) {
  const payload = await backendGet("/config/column-mappings", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "column_mappings");
}

export async function getColumnMappingDiff(
  leftId: PathValue<"/config/column-mappings/{column_mapping_id}/diff", "column_mapping_id">,
  rightId: QueryValue<"/config/column-mappings/{column_mapping_id}/diff", "other_id">
) {
  const payload = await backendGet("/config/column-mappings/{column_mapping_id}/diff", {
    params: {
      path: { column_mapping_id: leftId },
      query: { other_id: rightId }
    }
  });
  return getResponseField(payload, "diff");
}

export async function getTransformationHandlers() {
  const payload = await backendGet("/config/transformation-handlers");
  return getResponseArray(payload, "transformation_handlers");
}

export async function getPublicationKeys() {
  const payload = await backendGet("/config/publication-keys");
  return getResponseArray(payload, "publication_keys");
}

export async function getExtensionRegistrySources({ includeArchived = false } = {}) {
  const payload = await backendGet("/config/extension-registry-sources", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "extension_registry_sources");
}

type ExtensionRegistryRevisionOptions = {
  extensionRegistrySourceId?: QueryValue<
    "/config/extension-registry-revisions",
    "extension_registry_source_id"
  >;
};

export async function getExtensionRegistryRevisions({
  extensionRegistrySourceId
}: ExtensionRegistryRevisionOptions = {}) {
  const payload = await backendGet("/config/extension-registry-revisions", {
    params: {
      query: definedValues({
        extension_registry_source_id: extensionRegistrySourceId
      })
    }
  });
  return getResponseArray(payload, "extension_registry_revisions");
}

export async function getExtensionRegistryActivations() {
  const payload = await backendGet("/config/extension-registry-activations");
  return getResponseArray(payload, "extension_registry_activations");
}

export async function getFunctions() {
  const payload = await backendGet("/functions");
  return getResponseFieldOrFallback(payload, "functions", {});
}

export async function getHaEntities(
  entityClass: QueryValue<"/api/ha/entities", "entity_class"> = null
) {
  const payload = await backendGet("/api/ha/entities", {
    params: { query: { entity_class: entityClass } }
  });
  return getResponseArray(payload, "rows");
}

export async function getHaEntityHistory(
  entityId: PathValue<"/api/ha/entities/{entity_id}/history", "entity_id">,
  limit: QueryValue<"/api/ha/entities/{entity_id}/history", "limit"> = 50
) {
  const payload = await backendGet("/api/ha/entities/{entity_id}/history", {
    params: {
      path: { entity_id: entityId },
      query: { limit }
    }
  });
  return getResponseArray(payload, "rows");
}

export async function getHaBridgeStatus() {
  return backendGet("/api/ha/bridge/status");
}

export async function getHaMqttStatus() {
  return backendGet("/api/ha/mqtt/status");
}

export async function getHaPolicies() {
  const payload = await backendGet("/api/ha/policies");
  return getResponseArray(payload, "policies");
}

/**
 * Evaluation results together with the effective authority mode.
 *
 * Read from the list payload rather than /api/ha/policies/authority, which
 * 404s when no evaluator is wired; here an absent authority is a legitimate
 * "not evaluating" state the page renders, not an error.
 */
export async function getHaPolicyEvaluation() {
  const payload = await backendGet("/api/ha/policies");
  return {
    policies: getResponseArray(payload, "policies"),
    authority: getResponseField(payload, "authority")
  };
}

export async function getBatteryPlanOutcome(
  decisionMonth?: QueryValue<"/reports/battery-plan-outcome", "decision_month">
) {
  const payload = await backendGet("/reports/battery-plan-outcome", {
    params: { query: definedValues({ decision_month: decisionMonth }) }
  });
  return {
    rows: getResponseArray(payload, "rows"),
    values: getResponseArray(payload, "values"),
    decision: getResponseField(payload, "decision"),
    publicationKeys: getResponseArray(payload, "publication_keys"),
    sourceChecks: getResponseArray(payload, "source_checks"),
    assessmentsStopped: getResponseField(payload, "assessments_stopped")
  };
}

export async function getDecisionRecords(
  decisionKey?: QueryValue<"/control/decisions", "decision_key">
) {
  const payload = await backendGet("/control/decisions", {
    params: { query: definedValues({ decision_key: decisionKey }) }
  });
  return getResponseArray(payload, "decisions");
}

/**
 * Pack catalog built from the locally cached external registry: every pack
 * version with its compatibility badge, plus install state per pack.
 */
export async function getPackCatalog() {
  return backendGet("/control/packs");
}

export async function getPackHistory(
  packKey?: QueryValue<"/control/packs/history", "pack_key">
) {
  const payload = await backendGet("/control/packs/history", {
    params: { query: definedValues({ pack_key: packKey }) }
  });
  return getResponseArray(payload, "events");
}

type PackPlanBody = {
  action: "install" | "upgrade" | "rollback" | "disable" | "enable" | "pin" | "unpin";
  version?: string | null;
};

/**
 * Dry-run plan for one lifecycle change. The API writes nothing for a plan;
 * a malformed request (unknown action) comes back as null.
 */
export async function getPackChangePlan(packKey: string, body: PackPlanBody) {
  const { response, data } = await backendJsonRequest(
    "post",
    "/control/packs/{pack_key}/plan",
    {
      params: { path: { pack_key: packKey } },
      body: { action: body.action, version: body.version ?? null }
    }
  );
  if (response.status === 401) {
    redirect("/login");
  }
  return response.ok ? data : null;
}

/** Current reporting-layer subjects a declared decision can be made on. */
export async function getDecisionSubjects(
  decisionKey: PathValue<"/control/decisions/definitions/{decision_key}/subjects", "decision_key">,
  period?: QueryValue<"/control/decisions/definitions/{decision_key}/subjects", "period">
) {
  const payload = await backendGet("/control/decisions/definitions/{decision_key}/subjects", {
    params: {
      path: { decision_key: decisionKey },
      query: definedValues({ period })
    }
  });
  return {
    decision: getResponseField(payload, "decision"),
    subjects: getResponseArray(payload, "subjects")
  };
}

/** Commitments whose review is due or required (stopped ones never appear). */
export async function getDecisionReviews(
  decisionKey?: QueryValue<"/control/decisions/reviews", "decision_key">
) {
  const payload = await backendGet("/control/decisions/reviews", {
    params: { query: definedValues({ decision_key: decisionKey }) }
  });
  return getResponseArray(payload, "reviews");
}

export async function getPolicyDefinitions() {
  const payload = await backendGet("/control/policies");
  return getResponseArray(payload, "policies");
}

/**
 * Everything the authoring form needs to build a valid rule: the publications
 * it may reference with their comparable fields, and the rule schema version
 * to send back on create. The version stays backend-owned rather than pinned
 * in the frontend.
 */
export async function getReferenceablePublications() {
  const payload = await backendGet("/control/policies/referenceable-publications");
  return {
    publications: getResponseArray(payload, "publications"),
    ruleSchemaVersion: getResponseField(payload, "rule_schema_version")
  };
}

export async function getHaActions(
  limit: QueryValue<"/api/ha/actions", "limit"> = 50
) {
  const payload = await backendGet("/api/ha/actions", {
    params: { query: { limit } }
  });
  return getResponseArray(payload, "actions");
}

export async function getHaActionsStatus() {
  return backendGet("/api/ha/actions/status");
}

export async function getHaActionProposals() {
  const payload = await backendGet("/api/ha/actions/proposals");
  return getResponseArray(payload, "proposals");
}

/**
 * The shared, adapter-agnostic proposal queue (agents, assistant, policies,
 * HA). Filters are optional and pass straight through to the API.
 */
export async function getActionProposals({
  status,
  sourceKind
}: {
  status?: QueryValue<"/api/actions/proposals", "status">;
  sourceKind?: QueryValue<"/api/actions/proposals", "source_kind">;
} = {}) {
  const payload = await backendGet("/api/actions/proposals", {
    params: { query: definedValues({ status, source_kind: sourceKind }) }
  });
  return getResponseArray(payload, "proposals");
}

/**
 * Operator review model for one proposal: effect, diff-style change preview,
 * cited evidence with trust at draft vs now, and caveats.
 */
export async function getActionProposalReview(
  actionId: PathValue<"/api/actions/proposals/{action_id}/review", "action_id">
) {
  return backendGet("/api/actions/proposals/{action_id}/review", {
    params: { path: { action_id: actionId } }
  });
}

/** MCP tool catalog: what each agent tool reads, may change, and needs. */
export async function getAgentToolCatalog() {
  const payload = await backendGet("/api/agent/catalog");
  return getResponseArray(payload, "tools");
}

/** Agent identities observed in the proposal queue (not a registry). */
export async function getAgentPrincipals() {
  const payload = await backendGet("/api/agent/principals");
  return getResponseArray(payload, "principals");
}

export async function getHomelabServices() {
  const payload = await backendGet("/api/homelab/services");
  return getResponseArray(payload, "rows");
}

export async function getHomelabWorkloads() {
  const payload = await backendGet("/api/homelab/workloads");
  return getResponseArray(payload, "rows");
}

/**
 * Wallboard service health: name, host, status, uptime and 7-day CPU/memory
 * per service (service-health mart joined to the workload mart).
 */
export async function getServiceHealth() {
  return backendGet("/api/wallboard/services");
}

/** Wallboard per-room temperature/humidity/power from HA bridge entities. */
export async function getDeviceReadings() {
  return backendGet("/api/wallboard/devices");
}

/**
 * Wallboard event feed: ingestion runs, action proposals and HA alerts,
 * newest first. `since` is ISO-8601; the API defaults it to 12 hours ago.
 */
export async function getEventFeed(since?: QueryValue<"/api/wallboard/events", "since">) {
  return backendGet("/api/wallboard/events", {
    params: { query: definedValues({ since }) }
  });
}

/** Wallboard hourly kWh (household-clock hour buckets) for the house energy meter. */
export async function getPowerSeries(
  windowHours: QueryValue<"/api/wallboard/power", "window_hours"> = 24
) {
  return backendGet("/api/wallboard/power", {
    params: { query: { window_hours: windowHours } }
  });
}

export async function getTransformationPackages({ includeArchived = false } = {}) {
  const payload = await backendGet("/config/transformation-packages", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "transformation_packages");
}

type PublicationDefinitionOptions = {
  transformationPackageId?: QueryValue<
    "/config/publication-definitions",
    "transformation_package_id"
  >;
  includeArchived?: QueryValue<"/config/publication-definitions", "include_archived">;
};

export async function getPublicationDefinitions({
  transformationPackageId,
  includeArchived = false
}: PublicationDefinitionOptions = {}) {
  const payload = await backendGet("/config/publication-definitions", {
    params: {
      query: definedValues({
        transformation_package_id: transformationPackageId,
        include_archived: includeArchived
      })
    }
  });
  return getResponseArray(payload, "publication_definitions");
}

export async function getSourceAssets({ includeArchived = false } = {}) {
  const payload = await backendGet("/config/source-assets", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "source_assets");
}

export async function getIngestionDefinitions({ includeArchived = false } = {}) {
  const payload = await backendGet("/config/ingestion-definitions", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "ingestion_definitions");
}

export async function getExecutionSchedules({ includeArchived = false } = {}) {
  const payload = await backendGet("/config/execution-schedules", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "execution_schedules");
}

export async function getLocalUsers() {
  const payload = await backendGet("/auth/users");
  return getResponseArray(payload, "users");
}

export async function getServiceTokens({ includeRevoked = false } = {}) {
  const payload = await backendGet("/auth/service-tokens", {
    params: { query: { include_revoked: includeRevoked } }
  });
  return getResponseArray(payload, "service_tokens");
}

export async function getAuthAuditEvents(
  limit: QueryValue<"/control/auth-audit", "limit"> = 30
) {
  const payload = await backendGet("/control/auth-audit", {
    params: { query: { limit } }
  });
  return getResponseArray(payload, "auth_audit_events");
}

type SourceLineageOptions = {
  runId?: QueryValue<"/control/source-lineage", "run_id">;
  targetLayer?: QueryValue<"/control/source-lineage", "target_layer">;
};

export async function getSourceLineage({
  runId,
  targetLayer
}: SourceLineageOptions = {}) {
  const payload = await backendGet("/control/source-lineage", {
    params: {
      query: definedValues({
        run_id: runId,
        target_layer: targetLayer
      })
    }
  });
  return getResponseArray(payload, "lineage");
}

type PublicationAuditOptions = {
  runId?: QueryValue<"/control/publication-audit", "run_id">;
  publicationKey?: QueryValue<"/control/publication-audit", "publication_key">;
  summary?: boolean;
};

export async function getPublicationAudit({
  runId,
  publicationKey,
  summary
}: PublicationAuditOptions = {}) {
  const payload = await backendGet("/control/publication-audit", {
    params: {
      query: definedValues({
        run_id: runId,
        publication_key: publicationKey,
        summary
      })
    }
  });
  return getResponseArray(payload, "publication_audit");
}

type PublicationConfidenceOptions = {
  staleOnly?: QueryValue<"/control/confidence", "stale_only">;
  verdict?: QueryValue<"/control/confidence", "verdict">;
};

export async function getPublicationConfidence({
  staleOnly = false,
  verdict
}: PublicationConfidenceOptions = {}) {
  return backendGet("/control/confidence", {
    params: {
      query: definedValues({
        stale_only: staleOnly,
        verdict
      })
    }
  });
}

export async function getPublicationConfidenceDetail(
  publicationKey: PathValue<
    "/control/confidence/{publication_key}",
    "publication_key"
  >
) {
  return backendGet("/control/confidence/{publication_key}", {
    params: {
      path: {
        publication_key: publicationKey
      }
    }
  });
}

type ScheduleDispatchOptions = {
  scheduleId?: QueryValue<"/control/schedule-dispatches", "schedule_id">;
  status?: QueryValue<"/control/schedule-dispatches", "status">;
};

export async function getScheduleDispatches({
  scheduleId,
  status
}: ScheduleDispatchOptions = {}) {
  const payload = await backendGet("/control/schedule-dispatches", {
    params: {
      query: definedValues({
        schedule_id: scheduleId,
        status
      })
    }
  });
  return getResponseArray(payload, "dispatches");
}

export async function getScheduleDispatch(
  dispatchId: PathValue<"/control/schedule-dispatches/{dispatch_id}", "dispatch_id">
) {
  return backendGet("/control/schedule-dispatches/{dispatch_id}", {
    params: { path: { dispatch_id: dispatchId } }
  });
}

export async function getOperationalSummary() {
  return backendGet("/control/operational-summary");
}

export async function getTerminalCommands() {
  const payload = await backendGet("/control/terminal/commands");
  return getResponseArray(payload, "commands");
}

// Morning brief (Kotona B1): deterministic brief with lineage drill keys.
export async function getBriefing() {
  return backendGet("/api/briefing");
}

export async function getPublicationLineage(
  publicationKey: PathValue<"/api/lineage/publication/{publication_key}", "publication_key">
) {
  return backendGet("/api/lineage/publication/{publication_key}", {
    params: { path: { publication_key: publicationKey } }
  });
}

export async function getSourceFreshness() {
  const payload = await backendGet("/control/source-freshness");
  return getResponseArray(payload, "datasets");
}

export async function getTransformationAudit(
  runId: QueryValue<"/transformation-audit", "run_id">
) {
  const payload = await backendGet("/transformation-audit", {
    params: { query: definedValues({ run_id: runId }) }
  });
  return getResponseArray(payload, "rows");
}

export async function getBudgetVariance(
  budgetName: QueryValue<"/reports/budget-variance", "budget_name">,
  category: QueryValue<"/reports/budget-variance", "category_id">,
  periodLabel: QueryValue<"/reports/budget-variance", "period_label">
) {
  const payload = await backendGet("/reports/budget-variance", {
    params: {
      query: definedValues({
        budget_name: budgetName,
        category_id: category,
        period_label: periodLabel
      })
    }
  });
  return getResponseArray(payload, "rows");
}

export async function getBudgetEnvelopes(
  budgetName?: string,
  category?: string,
  periodLabel?: string
) {
  const payload = await backendGet("/reports/budget-envelopes", {
    params: {
      query: definedValues({
        budget_name: budgetName,
        category_id: category,
        period_label: periodLabel
      })
    }
  });
  return getResponseArray(payload, "rows");
}

export async function getBudgetProgress() {
  const payload = await backendGet("/reports/budget-progress");
  return getResponseArray(payload, "rows");
}

export async function getLoanOverview() {
  const payload = await backendGet("/reports/loan-overview");
  return getResponseArray(payload, "rows");
}

export async function getLoanSchedule(
  loanId: PathValue<"/reports/loan-schedule/{loan_id}", "loan_id">
) {
  const payload = await backendGet("/reports/loan-schedule/{loan_id}", {
    params: { path: { loan_id: loanId } }
  });
  return getResponseArray(payload, "rows");
}

export async function getLoanVariance(
  loanId: QueryValue<"/reports/loan-variance", "loan_id">
) {
  const payload = await backendGet("/reports/loan-variance", {
    params: { query: definedValues({ loan_id: loanId }) }
  });
  return getResponseArray(payload, "rows");
}

export async function getHouseholdCostModel(
  periodLabel: QueryValue<"/reports/household-cost-model", "period_label">,
  costType: QueryValue<"/reports/household-cost-model", "cost_type">
) {
  const payload = await backendGet("/reports/household-cost-model", {
    params: {
      query: definedValues({
        period_label: periodLabel,
        cost_type: costType
      })
    }
  });
  return getResponseArray(payload, "rows");
}

export async function getCostTrend() {
  const payload = await backendGet("/reports/cost-trend");
  return getResponseArray(payload, "rows");
}

export async function getAffordabilityRatios() {
  const payload = await backendGet("/reports/affordability-ratios");
  return getResponseArray(payload, "rows");
}

export async function getHomelabRoi() {
  const payload = await backendGet("/reports/homelab-roi");
  return getResponseArray(payload, "rows");
}

export async function getRecurringCostBaseline() {
  const payload = await backendGet("/reports/recurring-cost-baseline");
  return getResponseArray(payload, "rows");
}

// As-of reads of the current-only publications. The reporting layer keeps a
// dated snapshot per publication for each month that was the newest published
// month; `status` is "snapshot" when one exists for `asOf` and "no_history"
// when it does not (rows are then empty, never today's).
type PublicationSnapshotMeta = components["schemas"]["PublicationSnapshotModel"];
export type AsOfStatus =
  | "current"
  | "snapshot"
  | "no_history"
  | "legacy_denomination_unavailable";
type AsOfPayload = {
  as_of_status?: AsOfStatus;
  snapshot?: PublicationSnapshotMeta | null;
} | null;

function asOfResult<Row>(rows: Row[], payload: AsOfPayload) {
  return {
    rows,
    status: (payload?.as_of_status ?? "no_history") as AsOfStatus,
    snapshot: payload?.snapshot ?? null
  };
}

export async function getHouseholdOverviewAsOf(asOf: string) {
  const payload = await backendGet("/reports/household-overview", {
    params: { query: { as_of: asOf } }
  });
  return asOfResult(getResponseArray(payload, "rows"), payload);
}

export async function getAttentionItemsAsOf(asOf: string) {
  const payload = await backendGet("/reports/attention-items", {
    params: { query: { as_of: asOf } }
  });
  return asOfResult(getResponseArray(payload, "rows"), payload);
}

export async function getRecentChangesAsOf(asOf: string) {
  const payload = await backendGet("/reports/recent-changes", {
    params: { query: { as_of: asOf } }
  });
  return asOfResult(getResponseArray(payload, "rows"), payload);
}

export async function getAffordabilityRatiosAsOf(asOf: string) {
  const payload = await backendGet("/reports/affordability-ratios", {
    params: { query: { as_of: asOf } }
  });
  return asOfResult(getResponseArray(payload, "rows"), payload);
}

export async function getRecurringCostBaselineAsOf(asOf: string) {
  const payload = await backendGet("/reports/recurring-cost-baseline", {
    params: { query: { as_of: asOf } }
  });
  return asOfResult(getResponseArray(payload, "rows"), payload);
}

export async function getSubscriptionSummaryAsOf(asOf: string) {
  const payload = await backendGet("/reports/subscription-summary", {
    params: { query: { as_of: asOf } }
  });
  return asOfResult(getResponseArray(payload, "rows"), payload);
}

export async function getScenarios({ includeArchived = false } = {}) {
  const payload = await backendGet("/api/scenarios", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "rows");
}

export async function getScenarioCompareSets({ includeArchived = false } = {}) {
  const payload = await backendGet("/api/scenarios/compare-sets", {
    params: { query: { include_archived: includeArchived } }
  });
  return getResponseArray(payload, "rows");
}

export async function getScenarioMetadata(
  scenarioId: PathValue<"/api/scenarios/{scenario_id}", "scenario_id">
) {
  return backendGet("/api/scenarios/{scenario_id}", {
    params: { path: { scenario_id: scenarioId } }
  });
}

export async function getScenarioComparison(
  scenarioId: PathValue<"/api/scenarios/{scenario_id}/comparison", "scenario_id">
) {
  return backendGet("/api/scenarios/{scenario_id}/comparison", {
    params: { path: { scenario_id: scenarioId } }
  });
}

export async function getScenarioCashflow(
  scenarioId: PathValue<"/api/scenarios/{scenario_id}/cashflow", "scenario_id">
) {
  return backendGet("/api/scenarios/{scenario_id}/cashflow", {
    params: { path: { scenario_id: scenarioId } }
  });
}

export async function createHomelabCostBenefitScenario({
  monthlyCostDelta,
  label
}: {
  monthlyCostDelta: string;
  label?: string;
}) {
  const payload = await backendJsonRequest("post", "/api/scenarios/homelab-cost-benefit", {
    body: {
      monthly_cost_delta: monthlyCostDelta,
      label: label ?? null
    }
  });
  return payload.data;
}

export async function getHomelabCostBenefitComparison(
  scenarioId: PathValue<"/api/scenarios/{scenario_id}/comparison", "scenario_id">
) {
  return getScenarioComparison(scenarioId);
}
