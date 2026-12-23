// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/** @param {Request} request */
export async function POST(request) {
  const formData = await request.formData();
  const response = await backendRequest("post", "/config/transformation-packages", {
    cookieHeader: request.headers.get("cookie") || "",
    body: {
      transformation_package_id: String(
        formData.get("transformation_package_id") || ""
      ),
      name: String(formData.get("name") || ""),
      handler_key: String(formData.get("handler_key") || ""),
      version: Number.parseInt(String(formData.get("version") || "1"), 10) || 1,
      description: String(formData.get("description") || "") || null
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=transformation-package-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=transformation-package-created",
    { status: 303 }
  );
}
