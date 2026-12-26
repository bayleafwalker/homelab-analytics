// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ userId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const roleValue = String(formData.get("role") || "reader");
  const role =
    roleValue === "admin" || roleValue === "operator" || roleValue === "reader"
      ? roleValue
      : "reader";
  const response = await backendRequest("patch", "/auth/users/{user_id}", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { user_id: params.userId } },
    body: {
      role,
      enabled: String(formData.get("enabled") || "true") === "true"
    }
  });

  if (!response.ok) {
    return redirectTo("/control?error=update-failed", {
      status: 303
    });
  }
  return redirectTo("/control?notice=user-updated", {
    status: 303
  });
}
