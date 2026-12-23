// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/** @param {Request} request */
export async function POST(request) {
  const formData = await request.formData();
  const roleValue = String(formData.get("role") || "reader");
  const role =
    roleValue === "admin" || roleValue === "operator" || roleValue === "reader"
      ? roleValue
      : "reader";
  const response = await backendRequest("post", "/auth/users", {
    cookieHeader: request.headers.get("cookie") || "",
    body: {
      username: String(formData.get("username") || ""),
      password: String(formData.get("password") || ""),
      role
    }
  });

  if (!response.ok) {
    return redirectTo("/control?error=create-failed", {
      status: 303
    });
  }
  return redirectTo("/control?notice=user-created", {
    status: 303
  });
}
