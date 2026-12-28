// @ts-check

import { backendJsonRequest } from "@/lib/backend";
import { overlapErrorCode, readAnswers } from "@/lib/overlap-answers";
import { redirectTo } from "@/lib/redirect";

/**
 * Save what was said about the shared bookings, or take one answer back.
 *
 * @param {Request} request
 * @param {{ params: Promise<{ runId: string }> }} context
 */
export async function POST(request, context) {
  const { runId } = await context.params;
  const form = await request.formData();
  const leaveOut = form.get("leave_out") === "1";
  const takeBack = form.getAll("take_back").map(String);
  const { response, data, error } = await backendJsonRequest("post", "/runs/{run_id}/overlap", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { run_id: runId } },
    body: {
      leave_out: leaveOut,
      answers: leaveOut || takeBack.length ? [] : readAnswers(form),
      take_back: takeBack,
      request_id: String(form.get("request_id") || "") || null
    }
  });
  const page = `/runs/${encodeURIComponent(runId)}/overlap`;
  if (!response.ok || !data) {
    const code = overlapErrorCode(response.status, /** @type {any} */ (error)?.detail);
    return redirectTo(`${page}?error=${code}`, { status: 303 });
  }
  const later = data.figures_updated ? "" : "&later=1";
  const result = `/runs/${encodeURIComponent(data.run_id)}`;
  if (leaveOut) return redirectTo("/upload", { status: 303 });
  if (data.state === "waiting") {
    return redirectTo(`${result}/overlap?error=again`, { status: 303 });
  }
  if (takeBack.length) return redirectTo(`${page}?done=taken-back${later}`, { status: 303 });
  if (data.run_id !== runId) {
    return redirectTo(`/ingest-summary/${encodeURIComponent(data.run_id)}`, { status: 303 });
  }
  if (form.get("state") === "taken_back") {
    return redirectTo(`${result}/changed?did=brought-back${later}`, { status: 303 });
  }
  return redirectTo(`${page}?done=saved${later}`, { status: 303 });
}
