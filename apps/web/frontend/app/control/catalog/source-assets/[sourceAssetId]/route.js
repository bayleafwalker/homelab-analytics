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
  const response = await backendRequest("patch", "/config/source-assets/{source_asset_id}", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { source_asset_id: params.sourceAssetId } },
    body: {
      source_asset_id: String(formData.get("source_asset_id") || params.sourceAssetId || ""),
      source_system_id: String(formData.get("source_system_id") || ""),
      dataset_contract_id: String(formData.get("dataset_contract_id") || ""),
      column_mapping_id: String(formData.get("column_mapping_id") || ""),
      name: String(formData.get("name") || ""),
      asset_type: String(formData.get("asset_type") || ""),
      transformation_package_id:
        String(formData.get("transformation_package_id") || "") || null,
      description: String(formData.get("description") || "") || null,
      enabled: String(formData.get("enabled") || "true") === "true"
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=source-asset-update-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=source-asset-updated",
    { status: 303 }
  );
}
