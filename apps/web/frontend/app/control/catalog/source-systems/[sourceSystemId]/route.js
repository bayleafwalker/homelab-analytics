// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ sourceSystemId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest("patch", "/config/source-systems/{source_system_id}", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { source_system_id: params.sourceSystemId } },
    body: {
      source_system_id: String(formData.get("source_system_id") || params.sourceSystemId || ""),
      name: String(formData.get("name") || ""),
      source_type: String(formData.get("source_type") || ""),
      transport: String(formData.get("transport") || ""),
      schedule_mode: String(formData.get("schedule_mode") || ""),
      description: String(formData.get("description") || "") || null,
      enabled: String(formData.get("enabled") || "true") === "true"
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=source-system-update-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=source-system-updated",
    { status: 303 }
  );
}
