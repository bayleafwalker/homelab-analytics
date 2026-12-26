// @ts-check


import { backendRequest } from "@/lib/backend";
import { ruleDocumentFromForm } from "@/lib/policy-rule-form";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ policyId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest("patch", "/control/policies/{policy_id}", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { policy_id: params.policyId } },
    body: {
      display_name: String(formData.get("display_name") || ""),
      description: String(formData.get("description") || "") || null,
      rule_document: ruleDocumentFromForm(formData)
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/policies?error=update-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/policies?notice=policy-updated",
    { status: 303 }
  );
}
