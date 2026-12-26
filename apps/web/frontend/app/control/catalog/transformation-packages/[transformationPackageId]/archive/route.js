// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ transformationPackageId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "patch",
    "/config/transformation-packages/{transformation_package_id}/archive",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: { transformation_package_id: params.transformationPackageId }
      },
      body: {
        archived: String(formData.get("archived") || "true") === "true"
      }
    }
  );

  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=transformation-package-archive-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=transformation-package-archived",
    { status: 303 }
  );
}
