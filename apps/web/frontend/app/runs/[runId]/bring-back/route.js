// @ts-check

import { changeImport } from "@/lib/import-change";

/**
 * @param {Request} request
 * @param {{ params: { runId: string } }} context
 */
export async function POST(request, { params }) {
  return changeImport(request, params.runId, "bring-back");
}
