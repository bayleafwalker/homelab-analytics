// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/** @param {Request} request */
export async function POST(request) {
  const formData = await request.formData();
  const response = await backendRequest("post", "/config/publication-definitions", {
    cookieHeader: request.headers.get("cookie") || "",
    body: {
      publication_definition_id: String(
        formData.get("publication_definition_id") || ""
      ),
      transformation_package_id: String(
        formData.get("transformation_package_id") || ""
      ),
      publication_key: String(formData.get("publication_key") || ""),
      name: String(formData.get("name") || ""),
      description: String(formData.get("description") || "") || null
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/catalog?error=publication-definition-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/catalog?notice=publication-definition-created",
    { status: 303 }
  );
}
