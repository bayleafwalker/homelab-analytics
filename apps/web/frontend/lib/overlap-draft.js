// Choices about a waiting file that are not sent yet, kept in this browser only.
// They hold keys of rows, no payees or amounts, and are never sent by themselves.

import { EVERY, NEW, sortQuestions, withSuggestions } from "@/lib/overlap-answers";

const PREFIX = "overlap-draft:";

function storage() {
  try {
    return globalThis.localStorage || null;
  } catch {
    return null; // Blocked by the browser: the page works without.
  }
}

/** What one answer for all of them would say; another table needs another answer. */
function table(questions) {
  const { together } = sortQuestions(questions);
  const likely = withSuggestions(together, {});
  return together.map(({ row }) => `${row.key}=${likely[row.key]}`).sort().join("|");
}

export function keepDraft(runId, questions, { chosen, every, apart }) {
  try {
    storage()?.setItem(PREFIX + runId, JSON.stringify({ chosen, every, apart, table: table(questions) }));
  } catch {
    // Full or blocked: nothing is kept.
  }
}

/** The kept choices that the questions of today still offer, or null. */
export function readDraft(runId, questions, near) {
  let kept;
  try {
    kept = JSON.parse(storage()?.getItem(PREFIX + runId) || "null");
  } catch {
    return null;
  }
  if (!kept) return null;
  const chosen = {};
  for (const { row, candidates } of questions) {
    const value = kept.chosen?.[row.key];
    if (value === NEW || candidates.some((candidate) => candidate.key === value)) chosen[row.key] = value;
  }
  const known = [EVERY.likely, EVERY.apart, EVERY.each].includes(kept.every);
  const every = known && kept.table === table(questions) ? kept.every : null;
  const apart = {};
  for (const { row } of near) if (kept.apart?.[row.key] === true) apart[row.key] = true;
  return Object.keys(chosen).length || every || Object.keys(apart).length ? { chosen, every, apart } : null;
}

/** Forget the choices about every file that no longer waits. */
export function forgetDrafts(waitingRunIds) {
  try {
    const store = storage();
    if (!store) return;
    const open = new Set(waitingRunIds.map((runId) => PREFIX + runId));
    const names = Array.from({ length: store.length }, (_, index) => store.key(index));
    for (const name of names) if (name?.startsWith(PREFIX) && !open.has(name)) store.removeItem(name);
  } catch {
    // Blocked by the browser.
  }
}
