// @ts-check

import { changeOwnAccountAnswer } from "@/lib/own-account-change";

/**
 * @param {Request} request
 * @param {{ params: Promise<{ answerId: string }> }} context
 */
export async function POST(request, context) {
  const params = await context.params;
  return changeOwnAccountAnswer(request, params.answerId, "bring-back");
}
