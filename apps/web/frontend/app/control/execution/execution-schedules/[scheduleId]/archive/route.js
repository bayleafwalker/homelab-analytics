// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ scheduleId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const formData = await request.formData();
  const response = await backendRequest(
    "patch",
    "/config/execution-schedules/{schedule_id}/archive",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: { path: { schedule_id: params.scheduleId } },
      body: {
        archived: String(formData.get("archived") || "true") === "true"
      }
    }
  );
  if (!response.ok) {
    return redirectTo(
      "/control/execution?error=execution-schedule-archive-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/execution?notice=execution-schedule-archived",
    { status: 303 }
  );
}
