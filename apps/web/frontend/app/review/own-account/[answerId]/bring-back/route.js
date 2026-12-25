// @ts-check

import { changeOwnAccountAnswer } from "@/lib/own-account-change";

/**
 * @param {Request} request
 * @param {{ params: { answerId: string } }} context
 */
export async function POST(request, { params }) {
  return changeOwnAccountAnswer(request, params.answerId, "bring-back");
}
