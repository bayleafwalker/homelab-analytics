// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ columnMappingId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "patch",
    "/config/column-mappings/{column_mapping_id}/archive",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: { path: { column_mapping_id: params.columnMappingId } },
      body: {
        archived: String(formData.get("archived") || "true") === "true"
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=column-mapping-archive-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=column-mapping-archived",
    { status: 303 }
  );
}
