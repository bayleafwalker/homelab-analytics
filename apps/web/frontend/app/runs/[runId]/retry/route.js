// @ts-check


import { backendJsonRequest } from "@/lib/backend";
import { redirectTo } from "@/lib/redirect";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ runId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  const { response, data } = await backendJsonRequest("post", "/runs/{run_id}/retry", {
    cookieHeader: request.headers.get("cookie") || "",
    params: { path: { run_id: params.runId } }
  });

  if (!response.ok) {
    const error = response.status >= 500 ? "retry-server-fault" : "retry-failed";
    return redirectTo(
      `/runs/${params.runId}?error=${error}`,
      { status: 303 }
    );
  }

  const retriedRunId = data?.run?.run_id;
  if (!retriedRunId) {
    return redirectTo(`/runs/${params.runId}`, {
      status: 303
    });
  }
  // A saved run that was finished comes back under its own id.
  if (retriedRunId === params.runId) {
    return redirectTo(`/runs/${params.runId}?notice=import-finished`, { status: 303 });
  }
  return redirectTo(
    `/runs/${retriedRunId}?notice=retry-created&retry_of=${params.runId}`,
    { status: 303 }
  );
}
