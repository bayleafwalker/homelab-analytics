// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ scheduleId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const response = await backendRequest("delete", "/config/execution-schedules/{schedule_id}", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { schedule_id: params.scheduleId } }
  });
  if (!response.ok) {
    return redirectTo(
      "/control/execution?error=execution-schedule-delete-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/execution?notice=execution-schedule-deleted",
    { status: 303 }
  );
}
