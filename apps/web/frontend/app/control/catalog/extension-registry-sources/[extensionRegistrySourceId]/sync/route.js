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
    "/config/extension-registry-sources/{extension_registry_source_id}/sync",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: {
          extension_registry_source_id: params.extensionRegistrySourceId
        }
      },
      body: {
        activate: String(formData.get("activate") || "false") === "true"
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=extension-registry-source-sync-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=extension-registry-source-synced",
    { status: 303 }
  );
}
