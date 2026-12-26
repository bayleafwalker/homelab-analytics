"use strict";
// The Almanac pages never let a day, month or total look empty or complete
// while an account is missing. All data here is invented.

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const Module = require("node:module");

const FRONTEND = path.resolve(__dirname, "..");
const req = Module.createRequire(path.join(FRONTEND, "package.json"));
const esbuild = req("esbuild");
const React = req("react");
const { renderToStaticMarkup } = req("react-dom/server");

const Link = ({ href, children, scroll, replace, prefetch, ...rest }) =>
  React.createElement("a", { href, ...rest }, children);

function load(rel, stubs = {}) {
  const filename = path.join(FRONTEND, rel);
  const { outputFiles } = esbuild.buildSync({
    entryPoints: [filename],
    absWorkingDir: FRONTEND,
    bundle: true,
    write: false,
    format: "cjs",
    platform: "node",
    jsx: "automatic",
    loader: { ".js": "jsx" },
    external: ["react", "react/*", "next/*", ...Object.keys(stubs)]
  });
  const mod = new Module(filename, module);
  const original = Module._load;
  Module._load = function (request, parent, isMain) {
    if (parent === mod && request === "next/link") return { __esModule: true, default: Link };
    if (parent === mod && request in stubs) return stubs[request];
    if (parent === mod && request.startsWith("react")) return req(request);
    return original.call(this, request, parent, isMain);
  };
  try {
    mod._compile(outputFiles[0].text, filename);
  } finally {
    Module._load = original;
  }
  return mod.exports;
}

const { TEXTS } = load("lib/almanac/texts.js");
const { Calendar, CalendarKey, dayLabel } = load("components/almanac/calendar.js");
const { ChangeTable } = load("components/almanac/change.js");
const { newlyMissing, withFileRows } = load("lib/almanac/change.js");
const { DayPanel } = load("components/almanac/day-panel.js");
const { knownBetween, squareOf } = load("lib/almanac/model.js");
const render = (Component, props) => renderToStaticMarkup(React.createElement(Component, props));
const { en, fi } = TEXTS;

const day = (date, state, extra = {}) => ({ date, state, missing: [], holiday: null, figures: {}, ...extra });
const missing = (account) => ({ account, known_to: "2026-12-18", known_to_basis: "rows", known_from: null });
const view = {
  month: "2026-12",
  today: "2026-12-03",
  scales: { day: { EUR: "100" }, month: {} },
  days: [
    day("2026-12-01", "known"),
    day("2026-12-02", "some", { missing: [missing("Joint")] }),
    day("2026-12-03", "none", { missing: [missing("Joint"), missing("Current")] }),
    day("2026-12-04", "later")
  ]
};

test("a day with an account missing says so, and never only that nothing was paid", () => {
  assert.equal(
    dayLabel(en, view.days[1], "EUR", view.today),
    "Wednesday 2 December. Partly known: Joint missing. No payments in what is known."
  );
  assert.equal(dayLabel(en, view.days[0], "EUR", view.today), "Tuesday 1 December. No payments.");
  assert.match(dayLabel(en, view.days[2], "EUR", view.today), /Not known\.$/);
  assert.match(dayLabel(fi, view.days[1], "EUR", view.today), /Vain osa tiedossa: Joint puuttuu\./);
});

test("partly and wholly unknown days are drawn apart, and the key names what is there", () => {
  const html = render(Calendar, { t: en, view, currency: "EUR", hrefFor: (date) => `/?day=${date}` });
  for (const state of ["all", "some", "none today", "later"]) assert.match(html, new RegExp(`<td class="${state}"`));
  const key = render(CalendarKey, { t: en, view, currency: "EUR" });
  assert.match(key, /An account is missing/);
  assert.match(key, /Not known/);
  assert.doesNotMatch(key, />In<|More than fits|Only a move/);
});

test("an amount beyond the scale is written, not drawn larger", () => {
  assert.deepEqual(squareOf("48000", "3200"), { k: "1.000", over: true });
  assert.equal(squareOf("0", "3200"), null);
  const big = { ...view, days: [day("2026-12-01", "known", { figures: { EUR: { out: "48000", in: "0" } } })] };
  assert.match(render(Calendar, { t: en, view: big, currency: "EUR" }), /class="sq out over".*<b class="big">48k<\/b>/);
});

test("the day panel names who is missing and how far each is known", () => {
  const panel = {
    ...view.days[1],
    missing: [missing("Joint")],
    count: 0,
    rows: []
  };
  const html = render(DayPanel, { t: en, day: panel, accounts: [{ name: "Current" }, { name: "Joint" }] });
  assert.match(html, /No rows from Current\./);
  assert.match(html, /Joint, known up to its last row, 18 Dec\./);
  assert.doesNotMatch(html, /No payments\./);
});

test("a long day shows eight rows and keeps the rest one press away", () => {
  const rows = Array.from({ length: 19 }, (_, i) => ({
    payee: `Shop ${i}`, account: "Current", amount: "-1.00", currency: "EUR", own_move: false
  }));
  const html = render(DayPanel, { t: en, day: { ...view.days[0], count: 19, rows }, accounts: [] });
  assert.ok(html.indexOf("Shop 7") < html.indexOf("All 19 rows") && html.indexOf("All 19 rows") < html.indexOf("Shop 8"));
});

test("what one account knows of a month", () => {
  const periods = [{ from: "2026-07-01", to: "2026-11-30", basis: "rows" }];
  assert.deepEqual(knownBetween(periods, "2026-12-01", "2026-12-26"), { state: "none", to: "2026-11-30", rows: true });
  assert.equal(knownBetween(periods, "2026-11-01", "2026-11-30").state, "whole");
  assert.equal(knownBetween(periods, "2026-06-15", "2026-07-20").parts[0].from, "2026-07-01");
});

test("dates and money follow the language", () => {
  assert.equal(en.money("1234.5", "EUR"), "€1,234.50");
  const plain = (text) => text.replace(/\u00a0/g, " ");
  assert.equal(plain(fi.money("1234.5", "EUR")), "1 234,50 €");
  assert.equal(plain(fi.money("-2", "EUR", { signed: true })), "−2,00 €");
  assert.equal(fi.dayShort("2026-12-18"), "18.12.");
  assert.equal(en.dayShort("2026-12-18"), "18 Dec");
});

test("a month nothing will be known about reads not known, never zero", () => {
  const month = {
    month: "2026-11", currency: "EUR", income_before: "0", income_after: "0",
    expense_before: "40", expense_after: "0", known_before: true, known_after: false,
    missing_before: [], missing_after: ["Current", "Joint"]
  };
  const html = render(ChangeTable, { t: en, preview: { months: [month] } });
  assert.match(html, /November 2026 out<\/th><td class="n">€40\.00<\/td><td class="n"><b>not known<\/b>/);
  assert.doesNotMatch(html, /<b>€0\.00/);
  assert.deepEqual(newlyMissing(month, ["Joint"]), ["Current"]);
  const other = render(ChangeTable, {
    t: en,
    preview: { months: [], headline: [{ label: "Budget for 2026-12", before: "730", after: "640", currency: "EUR" }] }
  });
  assert.match(other, /Budget for 2026-12.*€730\.00.*€640\.00/);
});

test("the picture hatches the share that is the file's", () => {
  const days = [{ date: "2026-12-01", currency: "EUR", in_before: "4", in_after: "0", out_before: "30", out_after: "20" }];
  assert.deepEqual(withFileRows(view, days, "EUR", false).parts, { "2026-12-01": { in: 4, out: 10 } });
});

test("an account that joins or leaves is not also said to be incomplete", () => {
  const month = { missing_before: [], missing_after: ["Daily", "Card"] };
  assert.deepEqual(newlyMissing(month, ["Daily"]), ["Card"]);
});

const shell = { AlmanacShell: ({ children }) => children };
const accounts = [{ name: "Current", periods: [{ from: "2026-12-01", to: "2026-12-02", basis: "rows" }] }];
const unread = { questions: [], answers: [], failed: true };

async function page(rel, backend, props = { searchParams: {} }) {
  const mod = load(rel, {
    "next/navigation": { redirect: (to) => assert.fail(`redirected to ${to}`) },
    "@/components/almanac/shell": shell,
    "@/lib/backend": {
      getCurrentUser: async () => ({ role: "admin" }),
      getOwnAccounts: async () => ({ questions: [], answers: [] }),
      ...backend
    }
  });
  return renderToStaticMarkup(await mod.default(props));
}

test("the endpoint's code is told apart from any other failure", () => {
  const { almanacFailure } = load("lib/almanac/read.js");
  assert.equal(almanacFailure(503, { code: "calendar_updating" }), "updating");
  assert.equal(almanacFailure(503, { detail: { code: "calendar_updating" } }), "updating");
  assert.equal(almanacFailure(503, { detail: "x" }), "failed");
  assert.equal(almanacFailure(500, null), "failed");
});

test("Now shows a sentence and no figures while the calendar is updated or can't be read", async () => {
  for (const [failed, words] of [["updating", /The calendar is being updated\. Reload in a moment\./], ["failed", /The calendar couldn(&#x27;|')t be loaded/]]) {
    const html = await page("app/page.js", { getAlmanacMonth: async () => ({ view: null, failed }) });
    assert.match(html, words);
    assert.match(html, /<h1/);
    assert.doesNotMatch(html, /<table|€|class="sq/);
  }
  const later = await page("app/page.js", {
    getAlmanacMonth: async () => ({ view: { ...view, accounts, currencies: ["EUR"] }, failed: null }),
    getAlmanacDay: async () => ({ day: null, failed: "updating" })
  });
  assert.match(later, /being updated/);
  assert.doesNotMatch(later, /<table|€/);
});

test("the newest day with bookings reads as partly known when its file was loaded that day", () => {
  const figures = { EUR: { in: "0", out: "12", moves: 0, moves_in: "0", moves_out: "0", rows: 1 } };
  const loaded = { ...view, days: [day("2026-12-01", "some", { figures, missing: [missing("Current")] })] };
  const html = render(Calendar, { t: en, view: loaded, currency: "EUR" });
  assert.match(html, /<td class="some/);
  assert.doesNotMatch(html, /<td class="all/);
});

test("a month that rests on a last row says so", () => {
  const known = knownBetween([{ from: "2026-07-01", to: "2026-10-31", basis: "rows" }], "2026-10-01", "2026-10-31");
  assert.equal(known.endsOnRow, true);
  const stated = knownBetween([{ from: "2026-07-01", to: "2026-10-31", basis: "stated" }], "2026-10-01", "2026-10-31");
  assert.equal(stated.endsOnRow, false);
});

test("History and Now say when the answers about accounts couldn't be read", async () => {
  const history = await page("app/runs/changes/page.js", {
    getOwnAccounts: async () => unread,
    getImportHistory: async () => ({ entries: [], timezone: "UTC" })
  });
  assert.match(history, /role="alert"[^>]*>Your answers about accounts couldn(&#x27;|')t be loaded/);
  assert.doesNotMatch(history, /Nothing has happened yet/);
  const now = await page("app/page.js", {
    getOwnAccounts: async () => unread,
    getAlmanacMonth: async () => ({ view: { ...view, accounts: [] }, failed: null })
  });
  assert.match(now, /Questions about your accounts couldn(&#x27;|')t be loaded/);
});

test("Finnish sentences about a last row end once", () => {
  assert.equal(fi.accountTo("Koti", fi.dayShort("2026-12-18"), true), "Koti: tiedossa viimeiseen riviin, 18.12., asti.");
});
