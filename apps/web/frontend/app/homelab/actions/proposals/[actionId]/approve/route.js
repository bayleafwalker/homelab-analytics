// @ts-check


import { backendJsonRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ actionId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const { response, data } = await backendJsonRequest(
    "post",
    "/api/ha/actions/proposals/{action_id}/approve",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: { path: { action_id: params.actionId } }
    }
  );

  if (!response.ok) {
    return redirectTo(
      `/homelab?notice=approval-resolution-failed&action_id=${encodeURIComponent(params.actionId)}`,
      { status: 303 }
    );
  }

  const resolvedActionId = data?.action_id || params.actionId;
  return redirectTo(
    `/homelab?notice=approval-approved&action_id=${encodeURIComponent(resolvedActionId)}`,
    { status: 303 }
  );
}
