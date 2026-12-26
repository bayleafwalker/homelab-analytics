// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ sourceAssetId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "patch",
    "/config/source-assets/{source_asset_id}/archive",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: { path: { source_asset_id: params.sourceAssetId } },
      body: {
        archived: String(formData.get("archived") || "true") === "true"
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=source-asset-archive-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=source-asset-archived",
    { status: 303 }
  );
}
