// @ts-check


import { backendJsonRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ ingestionDefinitionId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const { response, data } = await backendJsonRequest(
    "post",
    "/ingest/ingestion-definitions/{ingestion_definition_id}/process",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: { ingestion_definition_id: params.ingestionDefinitionId }
      }
    }
  );

  if (!response.ok) {
    return redirectTo(
      "/control/execution?error=ingestion-process-failed",
      { status: 303 }
    );
  }
  const runId = data?.result?.run_ids?.[0];
  return redirectTo(
    runId ? `/runs/${runId}` : "/control/execution",
    { status: 303 }
  );
}
