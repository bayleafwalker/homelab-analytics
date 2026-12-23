// @ts-check


import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {FormDataEntryValue | null} value
 * @param {number} fallback
 */
function parseInteger(value, fallback) {
  const parsed = Number.parseInt(String(value || ""), 10);
  return Number.isNaN(parsed) ? fallback : parsed;
}

/** @param {Request} request */
export async function POST(request) {
  const formData = await request.formData();
  const response = await backendRequest("post", "/config/execution-schedules", {
    cookieHeader: request.headers.get("cookie") || "",
    body: {
      schedule_id: String(formData.get("schedule_id") || ""),
      target_kind: String(formData.get("target_kind") || ""),
      target_ref: String(formData.get("target_ref") || ""),
      cron_expression: String(formData.get("cron_expression") || ""),
      timezone: String(formData.get("timezone") || "UTC"),
      enabled: String(formData.get("enabled") || "true") === "true",
      max_concurrency: parseInteger(formData.get("max_concurrency"), 1)
    }
  });

  if (!response.ok) {
    return redirectTo(
      "/control/execution?error=execution-schedule-failed",
      { status: 303 }
    );
  }
  return redirectTo(
    "/control/execution?notice=execution-schedule-created",
    { status: 303 }
  );
}
