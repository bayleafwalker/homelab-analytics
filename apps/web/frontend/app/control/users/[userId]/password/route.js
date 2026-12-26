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
  const response = await backendRequest("post", "/auth/users/{user_id}/password", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { user_id: params.userId } },
    body: {
      password: String(formData.get("password") || "")
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control?error=password-reset-failed",
      {
        status: 303
      }
    );
  }
  return redirectTo("/control?notice=password-reset", {
    status: 303
  });
}
