// @ts-check


import { backendRequest } from "@/lib/backend";
import { resolutionRedirect, resolutionReason } from "@/lib/agent-proposal-resolution";
import { redirectTo } from "@/lib/redirect";

/**
 * Reject (dismiss) one proposal from the agent inbox with the operator's
 * reason. Dismissal is final: the proposal cannot be approved afterwards.
 *
 * @param {Request} request
 * @param {{ params: Promise<{ actionId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const reason = await resolutionReason(request);
  const response = await backendRequest(
    "post",
    "/api/actions/proposals/{action_id}/dismiss",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: { path: { action_id: params.actionId } },
      body: { reason }
    }
  );
  return redirectTo(
    resolutionRedirect(request, "dismissed", response.status, params.actionId),
    { status: 303 }
  );
}
