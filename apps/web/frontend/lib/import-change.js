// @ts-check

import { backendJsonRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * Take back an import or bring it back, then show it.
 *
 * @param {Request} request
 * @param {string} runId
 * @param {"take-back" | "bring-back"} action
 */
export async function changeImport(request, runId, action) {
  const form = await request.formData();
  const requestId = String(form.get("request_id") || "") || null;
  const options = {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { run_id: runId } },
    body: { request_id: requestId }
  };
  const { response, data, error } =
    action === "take-back"
      ? await backendJsonRequest("post", "/runs/{run_id}/take-back", options)
      : await backendJsonRequest("post", "/runs/{run_id}/bring-back", options);
  const page = `/runs/${encodeURIComponent(runId)}`;
  if (response.ok) {
    const done = action === "take-back" ? "taken-back" : "brought-back";
    const result = new URLSearchParams({ did: done });
    if (!data?.figures_updated) result.set("later", "1");
    const lang = String(form.get("lang") || "");
    if (lang) result.set("lang", lang);
    return redirectTo(`${page}/changed?${result}`, { status: 303 });
  }
  const { blocked_by_run_id: blockedBy, blocked_reason: reason } = /** @type {any} */ (error || {});
  if (reason === "needs_answers") return redirectTo(`${page}/overlap`, { status: 303 });
  if (reason === "unreadable" && !blockedBy) {
    return redirectTo(`${page}?error=file-unreadable`, { status: 303 });
  }
  if (blockedBy) {
    const query = new URLSearchParams({
      error: reason === "unreadable" ? "bring-back-unreadable" : "bring-back-refused",
      blocked_by: String(blockedBy)
    });
    return redirectTo(`${page}?${query}`, { status: 303 });
  }
  const code = response.status === 409 ? "already-changed" : "change-failed";
  return redirectTo(`${page}?error=${code}`, { status: 303 });
}
