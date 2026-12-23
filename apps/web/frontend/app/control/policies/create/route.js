// @ts-check


import { backendRequest } from "@/lib/backend";
import { ruleDocumentFromForm } from "@/lib/policy-rule-form";
import { redirectTo } from "@/lib/redirect";

/** @param {Request} request */
export async function POST(request) {
  const formData = await request.formData();
  const response = await backendRequest("post", "/control/policies", {
    cookieHeader: request.headers.get("cookie") || "",
    body: {
      display_name: String(formData.get("display_name") || ""),
      policy_kind: String(formData.get("policy_kind") || "declarative_rule"),
      description: String(formData.get("description") || "") || null,
      rule_schema_version: String(formData.get("rule_schema_version") || ""),
      rule_document: ruleDocumentFromForm(formData)
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/policies?error=create-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/policies?notice=policy-created",
    { status: 303 }
  );
}
