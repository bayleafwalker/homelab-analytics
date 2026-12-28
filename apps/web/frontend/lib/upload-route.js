import { NextResponse } from "next/server";

import { backendRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

function normalizeIssue(issue) {
  return {
    code: String(issue?.code || issue?.type || "upload_error"),
    message: String(issue?.message || issue?.msg || "Upload failed."),
    column: Array.isArray(issue?.loc)
      ? issue.loc.join(".")
      : (issue?.column ?? issue?.loc ?? null),
    row_number: issue?.row_number ?? null
  };
}

function buildUploadFeedback(response, payload, failureCode) {
  const run = payload?.run && typeof payload.run === "object" ? payload.run : null;
  const runIssues = Array.isArray(run?.issues) ? run.issues.map(normalizeIssue) : [];
  const detailIssues = Array.isArray(payload?.detail)
    ? payload.detail.map(normalizeIssue)
    : [];
  return {
    errorCode: failureCode,
    status: response.status,
    runId: typeof run?.run_id === "string" ? run.run_id : null,
    datasetName: typeof run?.dataset_name === "string" ? run.dataset_name : null,
    fileName: typeof run?.file_name === "string" ? run.file_name : null,
    sourceName: typeof run?.source_name === "string" ? run.source_name : null,
    // The import in the way, which the page offers to take back.
    blockedByRunId: run?.blocked_by_run_id || payload?.blocked_by_run_id || null,
    // "unreadable": that import's stored file can't be read; it is no duplicate.
    blockedReason: run?.blocked_reason || payload?.blocked_reason || null,
    detail:
      typeof payload?.error === "string"
        ? payload.error
        : typeof payload?.detail === "string"
          ? payload.detail
          : null,
    issues: (runIssues.length > 0 ? runIssues : detailIssues).slice(0, 8)
  };
}

function encodeUploadFeedback(feedback) {
  return Buffer.from(JSON.stringify(feedback), "utf-8").toString("base64url");
}

const PRE_LANDING_STATUSES = new Set([401, 403, 413, 422, 429]);

// The API answers {detail} from checks that run before landing. A bare {error}
// can also come from promotion, after the file has landed, so it proves nothing.
function refusedBeforeLanding(response, payload) {
  return (
    PRE_LANDING_STATUSES.has(response.status) ||
    (response.status >= 400 && response.status < 500 && typeof payload?.detail === "string")
  );
}

function promotionQualification(promotion) {
  if (!promotion) {
    return "The API did not report a promotion, so reporting may not include this file yet.";
  }
  if (promotion.skipped) {
    return `Reporting was not updated: ${promotion.skip_reason || "promotion was skipped"}.`;
  }
  return null;
}

// JSON result for in-page uploads. Every result carries an outcome and a message.
export function buildUploadOutcome(response, payload, failureCode) {
  const feedback = buildUploadFeedback(response, payload, failureCode);
  const run = feedback.runId
    ? {
        run_id: feedback.runId,
        source_name: feedback.sourceName,
        dataset_name: feedback.datasetName,
        file_name: feedback.fileName,
        row_count: payload.run.row_count ?? null,
        status: payload.run.status ?? null
      }
    : null;
  const result = {
    detail: feedback.detail,
    qualification: null,
    run,
    issues: feedback.issues,
    blocked_by_run_id: feedback.blockedByRunId,
    blocked_reason: feedback.blockedReason
  };
  if (run && response.ok && payload.run.passed !== false) {
    if (run.row_count === 0) {
      return {
        ...result,
        outcome: "empty",
        message: `${run.file_name || "The file"} has no data rows.`,
        qualification: promotionQualification(payload.promotion)
      };
    }
    const rows = typeof run.row_count === "number" ? ` ${run.row_count} rows` : "";
    return {
      ...result,
      outcome: "landed",
      message: `Landed${rows} from ${run.file_name || "the file"}.`,
      qualification: promotionQualification(payload.promotion)
    };
  }
  if (run && feedback.blockedReason === "needs_answers") {
    return {
      ...result,
      outcome: "held",
      message: "This file shares bookings with others. Nothing is imported until you have looked at them."
    };
  }
  if (run && feedback.issues.some((issue) => issue.code === "duplicate_file")) {
    return {
      ...result,
      outcome: "duplicate",
      message: "This file was already ingested, so it was not loaded again."
    };
  }
  if (run) {
    return {
      ...result,
      outcome: "rejected",
      message:
        feedback.blockedReason === "unreadable"
          ? "This file was not imported, because the stored file of an earlier import can't be read."
          : "The file was rejected. Nothing was added to reporting."
    };
  }
  if (refusedBeforeLanding(response, payload)) {
    return {
      ...result,
      outcome: "refused",
      message: `Nothing was ingested. ${feedback.detail || `The API refused the upload (${response.status}).`}`
    };
  }
  return {
    ...result,
    outcome: "unconfirmed",
    message:
      "The API did not confirm this upload. The file may or may not have been ingested; check run history before uploading it again."
  };
}

function wantsJson(request) {
  return (request.headers.get("accept") || "").includes("application/json");
}

async function proxyJsonUpload(request, backendPath, failureCode, formData) {
  let response;
  try {
    response = await backendRequest(backendPath, {
      method: "POST",
      cookieHeader: request.headers.get("cookie") || "",
      body: formData
    });
  } catch {
    response = { ok: false, status: 502 };
  }
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  const result = buildUploadOutcome(response, payload, failureCode);
  const status = result.outcome === "unconfirmed" ? 502 : response.status;
  return NextResponse.json(result, { status });
}

export async function proxyUploadRequest(
  request,
  {
    backendPath,
    failureCode,
    fields = {}
  }
) {
  const formData = await request.formData();
  for (const [name, value] of Object.entries(fields)) {
    if (value !== undefined && value !== null) {
      formData.set(name, String(value));
    }
  }
  if (wantsJson(request)) {
    return proxyJsonUpload(request, backendPath, failureCode, formData);
  }
  const response = await backendRequest(backendPath, {
    method: "POST",
    cookieHeader: request.headers.get("cookie") || "",
    body: formData
  });
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (payload?.run?.run_id && payload.run.blocked_reason === "needs_answers") {
    return redirectTo(`/runs/${payload.run.run_id}/overlap`, { status: 303 });
  }
  if (!response.ok || !payload?.run?.run_id) {
    const query = new URLSearchParams({ error: failureCode });
    const feedback = buildUploadFeedback(response, payload, failureCode);
    if (feedback.detail || feedback.issues.length > 0 || feedback.runId) {
      query.set("feedback", encodeUploadFeedback(feedback));
    }
    return redirectTo(`/upload?${query}`, { status: 303 });
  }
  return redirectTo(
    `/ingest-summary/${payload.run.run_id}`,
    { status: 303 }
  );
}
