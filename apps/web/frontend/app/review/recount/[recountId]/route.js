// @ts-check

import { backendJsonRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * The note about an update was seen; it is not shown again.
 *
 * @param {Request} request
 * @param {{ params: Promise<{ recountId: string }> }} context
 */
export async function POST(request, context) {
  const { recountId } = await context.params;
  const { response } = await backendJsonRequest("post", "/runs/recounts/{recount_id}/seen", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { recount_id: recountId } }
  });
  const said = response.ok ? "" : `?error=${encodeURIComponent("That could not be saved. Try again.")}`;
  return redirectTo(`/review${said}`, { status: 303 });
}
