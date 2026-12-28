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

/** What was asked about a row: a choice is only true for the same question. */
const offered = ({ candidates }) => candidates.map((candidate) => candidate.key).sort().join("|");

/** What one answer for all of them would say; another table needs another answer. */
function table(questions) {
  const { together } = sortQuestions(questions);
  const likely = withSuggestions(together, {});
  return together
    .map((question) => `${question.row.key}=${likely[question.row.key]}:${offered(question)}`)
    .sort()
    .join(" ");
}

/** Keep what is on the page now; answers hidden by one for all of them are not. */
export function keepDraft(runId, questions, near, { chosen, every, apart }) {
  const { together, single } = sortQuestions(questions);
  const open = every === EVERY.each ? [...together, ...single] : single;
  const rows = open
    .filter(({ row }) => chosen[row.key])
    .map((question) => [question.row.key, { value: chosen[question.row.key], of: offered(question) }]);
  const pairs = near.filter(({ row }) => apart[row.key]).map(({ row, partner }) => [row.key, partner.key]);
  try {
    storage()?.setItem(
      PREFIX + runId,
      JSON.stringify({
        chosen: Object.fromEntries(rows),
        every,
        table: table(questions),
        apart: Object.fromEntries(pairs)
      })
    );
  } catch {
    // Full or blocked: nothing is kept.
  }
}

/** The kept choices whose question is still exactly the same, or null. */
export function readDraft(runId, questions, near) {
  let kept;
  try {
    kept = JSON.parse(storage()?.getItem(PREFIX + runId) || "null");
  } catch {
    return null;
  }
  if (!kept) return null;
  const chosen = {};
  for (const question of questions) {
    const { row, candidates } = question;
    const { value, of } = kept.chosen?.[row.key] || {};
    const possible = value === NEW || candidates.some((candidate) => candidate.key === value);
    if (possible && of === offered(question)) chosen[row.key] = value;
  }
  const known = [EVERY.likely, EVERY.apart, EVERY.each].includes(kept.every);
  const every = known && kept.table === table(questions) ? kept.every : null;
  const apart = {};
  for (const { row, partner } of near) if (kept.apart?.[row.key] === partner.key) apart[row.key] = true;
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
