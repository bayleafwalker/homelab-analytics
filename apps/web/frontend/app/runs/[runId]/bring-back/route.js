// @ts-check

import { changeImport } from "@/lib/import-change";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ runId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  return changeImport(request, params.runId, "bring-back");
}
