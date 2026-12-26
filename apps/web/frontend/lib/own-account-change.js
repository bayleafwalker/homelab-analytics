// @ts-check

import { backendJsonRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

const BACK = ["/review", "/runs/changes"];

/** @param {number} status @param {any} error */
function code(status, error) {
  if (status !== 409) return "failed";
  const detail = String(error?.detail || "");
  if (detail.includes("answered")) return "answered";
  return detail.includes("no question") ? "gone" : "changed";
}

/**
 * Save "yes, it is this account", or "no" without one.
 *
 * @param {Request} request
 */
export async function answerOwnAccount(request) {
  const form = await request.formData();
  const accountId = String(form.get("account_id") || "") || null;
  const { response, data, error } = await backendJsonRequest(
    "post",
    "/own-accounts/questions/{run_id}/{row_number}",
    {
      cookieHeader: request.headers.get("cookie") || "",
      params: {
        path: {
          run_id: String(form.get("run_id")),
          row_number: Number(form.get("row_number"))
        }
      },
      body: {
        own: accountId !== null,
        account_id: accountId,
        request_id: String(form.get("request_id") || "") || null
      }
    }
  );
  if (!response.ok || !data) {
    return redirectTo(`/review?own_error=${code(response.status, error)}`, { status: 303 });
  }
  const later = data.figures_updated ? "" : "&later=1";
  return redirectTo(`/review?answered=${encodeURIComponent(data.answer_id)}${later}`, {
    status: 303
  });
}

/**
 * @param {Request} request
 * @param {string} answerId
 * @param {"take-back" | "bring-back"} action
 */
export async function changeOwnAccountAnswer(request, answerId, action) {
  const form = await request.formData();
  const asked = String(form.get("back") || "");
  const back = BACK.includes(asked) ? asked : "/review";
  const chosen = String(form.get("lang") || "");
  const lang = ["en", "fi"].includes(chosen) ? `&lang=${chosen}` : "";
  const options = {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { answer_id: answerId } },
    body: { request_id: String(form.get("request_id") || "") || null }
  };
  const { response, data, error } =
    action === "take-back"
      ? await backendJsonRequest("post", "/own-accounts/{answer_id}/take-back", options)
      : await backendJsonRequest("post", "/own-accounts/{answer_id}/bring-back", options);
  if (!response.ok) {
    return redirectTo(`${back}?own_error=${code(response.status, error)}${lang}`, { status: 303 });
  }
  const done = action === "take-back" ? "taken-back" : "brought-back";
  return redirectTo(`${back}?own=${done}${data?.figures_updated ? "" : "&later=1"}${lang}`, {
    status: 303
  });
}
