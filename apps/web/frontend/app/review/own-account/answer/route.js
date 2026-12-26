// @ts-check

import { answerOwnAccount } from "@/lib/own-account-change";

/** @param {Request} request */
export async function POST(request) {
  return answerOwnAccount(request);
}
