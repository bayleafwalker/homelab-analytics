// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/** @param {FormDataEntryValue | null} value */
function parseOptionalInteger(value) {
  if (!value) {
    return null;
  }
  const parsed = Number.parseInt(String(value), 10);
  return Number.isNaN(parsed) ? null : parsed;
}

/**
 * @param {Request} request
 * @param {{ params: Promise<{ ingestionDefinitionId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "patch",
    "/config/ingestion-definitions/{ingestion_definition_id}",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: { ingestion_definition_id: params.ingestionDefinitionId }
      },
      body: {
        ingestion_definition_id: String(
          formData.get("ingestion_definition_id") || params.ingestionDefinitionId || ""
        ),
        source_asset_id: String(formData.get("source_asset_id") || ""),
        transport: String(formData.get("transport") || ""),
        schedule_mode: String(formData.get("schedule_mode") || ""),
        source_path: String(formData.get("source_path") || ""),
        file_pattern: String(formData.get("file_pattern") || "*.csv"),
        processed_path: String(formData.get("processed_path") || "") || null,
        failed_path: String(formData.get("failed_path") || "") || null,
        poll_interval_seconds: parseOptionalInteger(formData.get("poll_interval_seconds")),
        request_url: null,
        request_method: null,
        request_headers: [],
        request_timeout_seconds: null,
        response_format: null,
        output_file_name: null,
        enabled: String(formData.get("enabled") || "true") === "true",
        source_name: String(formData.get("source_name") || "") || null
      }
    }
  );

  if (!response.ok) {
    return redirectTo(
      "/control/execution?error=ingestion-definition-update-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/execution?notice=ingestion-definition-updated",
    { status: 303 }
  );
}
