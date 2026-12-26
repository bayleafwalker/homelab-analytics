// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ publicationDefinitionId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "patch",
    "/config/publication-definitions/{publication_definition_id}/archive",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: { publication_definition_id: params.publicationDefinitionId }
      },
      body: {
        archived: String(formData.get("archived") || "true") === "true"
      }
    }
  );

  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=publication-definition-archive-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=publication-definition-archived",
    { status: 303 }
  );
}
