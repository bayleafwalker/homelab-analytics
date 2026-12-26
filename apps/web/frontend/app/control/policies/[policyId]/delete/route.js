// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ policyId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const response = await backendRequest("delete", "/control/policies/{policy_id}", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { policy_id: params.policyId } }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/policies?error=delete-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/policies?notice=policy-deleted",
    { status: 303 }
  );
}
