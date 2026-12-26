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
    "/config/publication-definitions/{publication_definition_id}",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: { publication_definition_id: params.publicationDefinitionId }
      },
      body: {
        publication_definition_id: String(
          formData.get("publication_definition_id") ||
            params.publicationDefinitionId ||
            ""
        ),
        transformation_package_id: String(
          formData.get("transformation_package_id") || ""
        ),
        publication_key: String(formData.get("publication_key") || ""),
        name: String(formData.get("name") || ""),
        description: String(formData.get("description") || "") || null
      }
    }
  );

  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=publication-definition-update-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=publication-definition-updated",
    { status: 303 }
  );
}
