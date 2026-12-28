// The questions about a file that shares bookings with others, as a form.
// A field per booking, `row.<key>`; its value is the key of the booking it is
// the same as, or NEW. Usable without JavaScript.

export const NEW = "new";
const FIELD = "row.";
const LIKELY = "likely.";
/** One answer for the whole file, or a decision per booking. */
export const EVERY = { field: "every", likely: "likely", apart: "apart", each: "each" };

export function fieldName(key) {
  return `${FIELD}${key}`;
}

export function likelyName(key) {
  return `${LIKELY}${key}`;
}

/** What one answer can confirm together, and what needs an answer each. */
export function sortQuestions(questions) {
  const certain = questions.filter((question) => question.certain);
  if (certain.length < 2) return { together: [], single: questions };
  return { together: certain, single: questions.filter((question) => !question.certain) };
}

/** The answers in a sent form. `paired` rows are only sent when they are not the same. */
export function readAnswers(form) {
  const paired = new Set(form.getAll("paired").map(String));
  const answers = [];
  const every = form.get(EVERY.field);
  const forAll = new Set();
  for (const [name, value] of form.entries()) {
    if (!name.startsWith(LIKELY) || ![EVERY.likely, EVERY.apart].includes(String(every))) continue;
    const row = name.slice(LIKELY.length);
    forAll.add(row);
    const alone = every === EVERY.apart || value === NEW;
    answers.push({ row, same_as: alone ? null : String(value) });
  }
  for (const [name, value] of form.entries()) {
    if (!name.startsWith(FIELD) || forAll.has(name.slice(FIELD.length))) continue;
    const row = name.slice(FIELD.length);
    if (value === NEW) answers.push({ row, same_as: null });
    else if (!paired.has(row)) answers.push({ row, same_as: String(value) });
  }
  return answers;
}

/** The suggestions for everything not chosen yet, never one booking twice. */
export function withSuggestions(questions, chosen) {
  const next = { ...chosen };
  const used = new Set(Object.values(chosen));
  for (const { row, suggested } of questions) {
    if (next[row.key]) continue;
    const free = suggested && !used.has(suggested);
    next[row.key] = free ? suggested : NEW;
    if (free) used.add(suggested);
  }
  return next;
}

/** The bookings that were chosen for more than one row. */
export function chosenTwice(chosen) {
  const seen = new Set();
  const twice = new Set();
  for (const value of Object.values(chosen)) {
    if (value === NEW) continue;
    if (seen.has(value)) twice.add(value);
    seen.add(value);
  }
  return twice;
}

const ERRORS = {
  all: "Nothing was changed. Answer every question first.",
  one: "Nothing was changed. One booking can be the same as only one other.",
  imported:
    "Nothing was changed. This file was imported already, perhaps in another tab. The answers given then are below; you can change them here.",
  again: "Nothing was changed. The questions have changed since: look at them again.",
  failed: "Nothing was changed. Try again."
};

export function overlapError(code) {
  return code ? ERRORS[code] || ERRORS.failed : "";
}

export function overlapErrorCode(status, detail) {
  if (status !== 409) return "failed";
  const text = String(detail || "");
  if (text.includes("every question")) return "all";
  if (text.includes("imported already")) return "imported";
  return text.includes("only one other") ? "one" : "again";
}
