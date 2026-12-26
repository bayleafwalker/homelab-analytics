// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ sourceAssetId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const response = await backendRequest("delete", "/config/source-assets/{source_asset_id}", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { source_asset_id: params.sourceAssetId } }
  });
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=source-asset-delete-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=source-asset-deleted",
    { status: 303 }
  );
}
