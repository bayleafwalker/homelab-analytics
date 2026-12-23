// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: { ingestionDefinitionId: string } }} context
 */
export async function POST(request, { params }) {
  const response = await backendRequest(
    "delete",
    "/config/ingestion-definitions/{ingestion_definition_id}",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: { ingestion_definition_id: params.ingestionDefinitionId }
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/execution?error=ingestion-definition-delete-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/execution?notice=ingestion-definition-deleted",
    { status: 303 }
  );
}
