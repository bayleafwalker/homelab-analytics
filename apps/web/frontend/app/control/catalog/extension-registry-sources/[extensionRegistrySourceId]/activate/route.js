// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ extensionRegistrySourceId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "post",
    "/config/extension-registry-sources/{extension_registry_source_id}/activate",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: {
          extension_registry_source_id: params.extensionRegistrySourceId
        }
      },
      body: {
        extension_registry_revision_id: String(
          formData.get("extension_registry_revision_id") || ""
        )
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=extension-registry-source-activate-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=extension-registry-source-activated",
    { status: 303 }
  );
}
