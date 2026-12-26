// @ts-check


import { backendJsonRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ actionId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const { response } = await backendJsonRequest(
    "post",
    "/api/ha/actions/proposals/{action_id}/dismiss",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: { path: { action_id: params.actionId } }
    }
  );

  if (!response.ok) {
    return redirectTo(
      `/retro/operations?notice=approval-resolution-failed&action_id=${encodeURIComponent(params.actionId)}`,
      { status: 303 }
    );
  }

  return redirectTo(
    `/retro/operations?notice=approval-dismissed&action_id=${encodeURIComponent(params.actionId)}`,
    { status: 303 }
  );
}
