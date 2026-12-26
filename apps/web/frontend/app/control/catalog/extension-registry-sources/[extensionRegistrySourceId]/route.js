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
    "patch",
    "/config/extension-registry-sources/{extension_registry_source_id}",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: {
          extension_registry_source_id: params.extensionRegistrySourceId
        }
      },
      body: {
        extension_registry_source_id: String(
          formData.get("extension_registry_source_id") ||
            params.extensionRegistrySourceId ||
            ""
        ),
        name: String(formData.get("name") || ""),
        source_kind: String(formData.get("source_kind") || "path"),
        location: String(formData.get("location") || ""),
        desired_ref: String(formData.get("desired_ref") || "") || null,
        subdirectory: String(formData.get("subdirectory") || "") || null,
        auth_secret_name: String(formData.get("auth_secret_name") || "") || null,
        auth_secret_key: String(formData.get("auth_secret_key") || "") || null,
        enabled: String(formData.get("enabled") || "true") === "true"
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=extension-registry-source-update-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=extension-registry-source-updated",
    { status: 303 }
  );
}
