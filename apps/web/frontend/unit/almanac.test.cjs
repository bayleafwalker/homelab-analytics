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
  assert.match(html, /Joint, known up to 18 Dec, going by its bookings\./);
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
  assert.match(html, /November 2026 out<\/span><\/th><td[^>]*><span class="rtableValue">€40\.00<\/span><\/td><td[^>]*><span class="rtableValue"><b>not known<\/b>/);
  assert.doesNotMatch(html, /<b>€0\.00/);
  assert.deepEqual(newlyMissing(month, ["Joint"]), ["Current"]);
  const other = render(ChangeTable, {
    t: en,
    preview: { months: [], headline: [{ label: "Budget for 2026-12", before: "730", after: "640", currency: "EUR" }] }
  });
  assert.match(other, /Budget for December 2026.*€730\.00.*€640\.00/);
});

test("the picture hatches the share that is the file's", () => {
  const days = [{ date: "2026-12-01", currency: "EUR", in_before: "4", in_after: "0", out_before: "30", out_after: "20" }];
  assert.deepEqual(withFileRows(view, days, "EUR", false).parts, { "2026-12-01": { in: 4, out: 10 } });
});

test("an account that joins or leaves is not also said to be incomplete", () => {
  const month = { missing_before: [], missing_after: ["Daily", "Card"] };
  assert.deepEqual(newlyMissing(month, ["Daily"]), ["Card"]);
});

const shell = {
  AlmanacShell: ({ title, eyebrow, lede, children }) =>
    React.createElement(React.Fragment, null, eyebrow || "NO EYEBROW", React.createElement("h1", null, title), lede, children)
};
const accounts = [{ name: "Current", periods: [{ from: "2026-12-01", to: "2026-12-02", basis: "rows" }] }];
const unread = { questions: [], answers: [], failed: true };

async function page(rel, backend, props = { searchParams: {} }) {
  const mod = load(rel, {
    "next/navigation": { redirect: (to) => { throw new Error(`redirected to ${to}`); }, useRouter: () => ({}) },
    "@/components/almanac/shell": shell,
    "@/lib/backend": {
      getCurrentUser: async () => ({ role: "admin" }),
      getOwnAccounts: async () => ({ questions: [], answers: [] }),
      getOpenOverlaps: async () => ({ files: [], waiting: [] }),
      getRecounts: async () => [],
      getImportHistory: async () => ({ entries: [], timezone: "UTC" }),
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
    assert.match(html, /^Today<h1/);
    const finnish = await page("app/page.js", { getAlmanacMonth: async () => ({ view: null, failed }) }, { searchParams: { lang: "fi" } });
    assert.match(finnish, /^Tänään<h1/);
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
  assert.equal(fi.accountTo("Koti", fi.dayShort("2026-12-18"), true), "Koti: tiedossa 18.12. asti tapahtumien perusteella.");
});

// -- review round 2 ---------------------------------------------------------

const noAccounts = { ...view, accounts: [], currencies: [], days: [day("2026-12-01", "none")], scales: { day: {}, month: {} } };
const bankEntry = (action) => ({ run_id: "r1", seq: 1, action, at: "2026-12-02T10:00:00Z", file_name: "a.csv", dataset_name: "account_transactions", accounts: ["Current"] });
const history = (entries, more = {}) => async () => ({ entries, timezone: "UTC", ...more });

test("Now tells a household whose files were all taken back from one that never had any", async () => {
  const now = (read) => page("app/page.js", { getAlmanacMonth: async () => ({ view: noAccounts, failed: null }), getImportHistory: read });
  const none = await now(history([]));
  assert.match(none, /No bank file has been brought in/);
  const back = await now(history([bankEntry("taken_back"), bankEntry("imported")]));
  assert.match(back, /No bank file counts now/);
  assert.doesNotMatch(back, /has been brought in/);
  assert.match(back, /href="\/runs\/changes"/);
  const loans = await now(history([{ ...bankEntry("imported"), dataset_name: "loan_repayments", accounts: [] }]));
  assert.match(loans, /No bank file has been brought in/);
});

const monthRow = (extra) => ({
  month: "2026-12", currency: "EUR", income_before: "0", income_after: "0", expense_before: "700", expense_after: "0",
  known_before: false, known_after: false, missing_before: [], missing_after: [], ...extra
});

test("money that moves is listed, and the totals are not said to stay", () => {
  const html = render(ChangeTable, { t: en, preview: { months: [monthRow()] } });
  assert.match(html, /December 2026 out<\/span><\/th><td[^>]*><span class="rtableValue">€700\.00<\/span><\/td><td[^>]*><span class="rtableValue"><b>not known<\/b>/);
  assert.doesNotMatch(html, /December 2026 in|€0\.00/);
  const days = render(ChangeTable, { t: en, preview: { months: [], days: [{ date: "2026-12-01", currency: "EUR" }] } });
  assert.doesNotMatch(days, /totals stay the same/);
  assert.match(days, /Some days change/);
  assert.match(render(ChangeTable, { t: en, preview: { months: [], days: [] } }), /totals stay the same/);
});

test("nothing there reads as not known, and a real zero as zero", () => {
  const line = (after) => render(ChangeTable, {
    t: en,
    preview: { months: [], headline: [{ label: "Left to pay on loans", currency: "EUR", before: "29550.00", after }] }
  });
  assert.match(line("0"), /€29,550\.00<\/span><\/td><td[^>]*><span class="rtableValue"><b>not known/);
  assert.match(line("0.00"), /<b>€0\.00/);
});

test("the picture gets a scale from the days that return, and counts the hatched ones", () => {
  const days = [
    { date: "2026-12-01", currency: "EUR", in_before: "0", in_after: "0", out_before: "0", out_after: "40" },
    { date: "2026-12-02", currency: "EUR", in_before: "5", in_after: "5", out_before: "1", out_after: "1" }
  ];
  const shown = withFileRows(noAccounts, days, "EUR", true);
  assert.equal(shown.view.scales.day.EUR, 40);
  assert.deepEqual(Object.keys(shown.parts), ["2026-12-01"]);
  assert.match(render(Calendar, { t: en, view: shown.view, currency: "EUR", parts: shown.parts }), /class="sq out"/);
});

const KINDS = {
  loans: ["loan_name", "outstanding"], budgets: ["budget_name"], subscriptions: ["service_name"], prices: ["unit_price"],
  account: ["booked_at", "account_id"]
};
const changedRun = (kind, extra = {}) => ({
  run_id: "r1", file_name: `${kind}.csv`, header: KINDS[kind], taken_back: true, can_take_back: false, can_bring_back: true,
  changes: [{ seq: 1, action: "imported" }, { seq: 2, action: "taken_back" }], ...extra
});
const reverse = {
  months: [], days: [], accounts_gone: [], accounts_added: [],
  headline: [{ label: "Left to pay on loans", currency: "EUR", before: "0", after: "29550.00" }]
};

function changed(run, backend = {}, searchParams = {}) {
  return page("app/runs/[runId]/changed/page.js", {
    getRun: async () => run,
    getImportHistory: history([]),
    getImportChangePreview: async () => ({ preview: reverse }),
    getAlmanacMonth: async () => ({ view: null, failed: "updating" }),
    ...backend
  }, { params: { runId: "r1" }, searchParams });
}

test("the result page of every kind of file stands without the calendar", async () => {
  for (const kind of Object.keys(KINDS)) {
    for (const failed of ["updating", "failed"]) {
      for (const preview of [reverse, null, { ...reverse, headline: [] }]) {
        const html = await changed(changedRun(kind), {
          getAlmanacMonth: async () => ({ view: null, failed }),
          getImportChangePreview: async () => ({ preview })
        });
        assert.match(html, new RegExp(`${kind}\\.csv no longer counts`));
      }
    }
  }
});

test("a loan file's result says what changed, without a calendar", async () => {
  const html = await changed(changedRun("loans"), { getAlmanacMonth: async () => assert.fail("read the calendar") });
  assert.match(html, /Left to pay on loans: now not known, before €29,550\.00\./);
  assert.doesNotMatch(html, /<table|See December|calendar/);
});

test("figures are said to follow only while they do, and an untouched file has no result", async () => {
  const settled = await changed(changedRun("loans"), {}, { later: "1" });
  assert.doesNotMatch(settled, /will follow/);
  const waiting = await changed(changedRun("loans"), { getImportChangePreview: async () => ({ preview: null }) }, { later: "1" });
  assert.match(waiting, /will follow/);
  await assert.rejects(
    changed(changedRun("loans", { taken_back: false, can_take_back: true, changes: [{ seq: 1, action: "imported" }] })),
    /redirected to \/runs\/r1/
  );
});

test("Finnish reads as Finnish", () => {
  assert.match(fi.versusSome(["Current"], "20.12.", "1 €", "20.11.", "2 €"), /^Tililtä Current /);
  assert.match(fi.versusSome(["A", "B"], "20.12.", "1 €", "20.11.", "2 €"), /^Tileiltä A ja B /);
  assert.match(fi.partly(["A"]), /A puuttuu\./);
  assert.match(fi.partly(["A", "B"]), /A ja B puuttuvat\./);
  assert.equal(
    fi.versusAll("20.12.", "1 €", "20.11.", "2 €", true),
    "Kaikki tilit ovat tiedossa 20.12. asti. Siihen mennessä menoja oli 1 €. 20.11. mennessä niitä oli 2 €."
  );
  assert.equal(fi.headline("Budget for 2026-02"), "Budjetti, helmikuu 2026");
  const prices = render(ChangeTable, {
    t: fi,
    preview: { months: [], headline: [{ label: "Sähkö, energy from 2026-02-01", currency: "", before: "6.5 EUR", after: "0.0789 EUR, 12 EUR" }] }
  });
  assert.match(prices.replace(/\s/g, " "), /6,50 €.*0,0789 €, 12,00 €/);
});

test("the words the newcomer asked for", () => {
  assert.equal(en.net("€1", 1, true), "As far as is known, €1 more came in than went out.");
  assert.equal(en.accountTo("A", "18 Dec", true), "A: known up to 18 Dec, going by its bookings.");
  assert.equal(fi.accountTo("A", "18.12.", true), "A: tiedossa 18.12. asti tapahtumien perusteella.");
  assert.equal(en.key.later, "Still to come");
  assert.equal(en.monthsDots, "A dotted month: nothing is known.");
  assert.equal(en.bringFile, "Bring in a file");
});

test("the key names the chosen day, and the week numbers have a heading", () => {
  assert.match(render(CalendarKey, { t: en, view, currency: "EUR", chosen: "2026-12-01" }), /Chosen day/);
  assert.doesNotMatch(render(CalendarKey, { t: en, view, currency: "EUR" }), /Chosen day/);
  assert.match(render(Calendar, { t: en, view, currency: "EUR" }), /<th[^>]*class="wk"[^>]*>(<span[^>]*>)?Week/);
});

test("a month no account knows whole, and some partly, says partly", () => {
  const { Months } = load("components/almanac/months.js");
  const month = (name, whole, partly) => ({ month: name, in: null, out: null, accounts_whole: whole, accounts_partly: partly, accounts_total: 3 });
  const html = render(Months, { t: en, months: [month("2026-11", 0, 0), month("2026-12", 0, 2)], scale: "1", currency: "EUR", thisMonth: "2026-12", href: (p) => p });
  assert.equal(html.match(/partly/g).length, 1);
  assert.match(html, />0<span aria-hidden="true">\/<\/span>/);
});

test("on a phone the one sentence is the comparison, when there is one", async () => {
  const totals = { EUR: { in: "10", out: "5", net: "5", moves: 0, accounts_whole: 1, accounts_total: 1, complete: false } };
  const comparison = { EUR: { accounts: ["Current"], all_accounts: false, to: "2026-12-02", previous_to: "2026-11-02", out: "5", previous_out: "4" } };
  const now = (found) => page("app/page.js", {
    getAlmanacMonth: async () => ({ view: { ...view, accounts, currencies: ["EUR"], totals, comparison: found, months: { EUR: [] } }, failed: null }),
    getAlmanacDay: async () => ({ day: { date: "2026-12-03", state: "none", missing: [], rows: [], holiday: null }, failed: null })
  });
  const html = await now(comparison);
  assert.match(html, /<p class="wide">€5\.00 more came in/);
  assert.match(html, /<\/p><p>From Current/);
  assert.match(html, /<details class="narrow"><summary>[^<]*<\/summary><p>€5\.00 more came in/);
  assert.match(await now({}), /<p>€5\.00 more came in/);
});

test("a refusal, the ways to put a file back and the missing-data notice are in Finnish", async () => {
  const run = { run_id: "r1", file_name: "a.csv", header: KINDS.account, taken_back: true, can_take_back: false, can_bring_back: true, file_unreadable: true };
  const blockedBy = { run_id: "r2", file_name: "b.csv", file_unreadable: true, can_take_back: true, taken_back: false };
  const change = (answer) => page("app/runs/[runId]/change/page.js", {
    getRun: async () => run,
    getBlockingRun: async () => blockedBy,
    getImportHistory: history([]),
    getImportChangePreview: async () => ({ preview: null, refusal: "Nothing was changed: English.", ...answer })
  }, { params: { runId: "r1" }, searchParams: { lang: "fi" } });
  const unreadable = await change({ blockedByRunId: "r2", blockedReason: "unreadable" });
  assert.doesNotMatch(unreadable, /Nothing was changed|If you used|Otherwise restore|Last resort|Take back, without/);
  assert.match(unreadable, /Mitään ei muutettu: aiemman tuonnin/);
  assert.match(await change({ blockedByRunId: null, blockedReason: "unreadable" }), /Mitään ei muutettu: tämän tuonnin/);
  const overlap = await change({ blockedByRunId: "r2", blockedReason: null });
  assert.doesNotMatch(overlap, /Nothing was changed: English/);
  assert.match(await change({}), /lang="en">Nothing was changed: English\./);
  const { UnpublishedNotice } = load("components/unpublished-notice.js", {
    "../lib/unpublished": { unpublishedPublications: () => ["x"], uploadsFor: () => ["a budget file"] }
  });
  assert.match(render(UnpublishedNotice, { words: fi.shell.unpublished }), /budjettitiedosto/);
  assert.match(render(UnpublishedNotice, {}), /Upload a budget file to fill it/);
});

test("History says when it lists only the newest, and keeps the language when an answer changes", async () => {
  const entries = [bankEntry("imported")];
  const list = (more) => page("app/runs/changes/page.js", { getImportHistory: history(entries, more) });
  assert.match(await list({ total: 350 }), /The newest 1 of 350/);
  assert.doesNotMatch(await list({ total: 1 }), /newest 1/);
  const { changeOwnAccountAnswer } = load("lib/own-account-change.js", {
    "@/lib/backend": { backendJsonRequest: async () => ({ response: { ok: true }, data: { figures_updated: true } }) },
    "@/lib/redirect": { redirectTo: (to) => to }
  });
  const post = new Request("http://web/x", { method: "POST", body: new URLSearchParams({ back: "/runs/changes", lang: "fi" }) });
  assert.equal(await changeOwnAccountAnswer(post, "a1", "take-back"), "/runs/changes?own=taken-back&lang=fi");
});

test("a sum under a thousand fits a phone's narrow month", () => {
  assert.equal(en.compact("982.4"), "982");
  assert.equal(fi.compact("982.4"), "982");
  assert.equal(en.compact("3682"), "3.7k");
});

// -- 0.3.1: one site -------------------------------------------------------

const fs = require("node:fs");

test("the calendar's stylesheet has no colours or fonts of its own", () => {
  const css = fs.readFileSync(path.join(FRONTEND, "app/almanac.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  assert.doesNotMatch(css, /#[0-9a-f]{3,8}\b|\b(rgba?|hsla?|oklch|light-dark)\(|@font-face|@import/i);
  for (const [, value] of css.matchAll(/font-family:\s*([^;]+);/g)) assert.match(value, /^(var\(--font-(serif|sans)\)|inherit)$/);
  // Every rule stays inside the calendar's own part of a page.
  for (const [, selector] of css.matchAll(/(?:^|[{}])\s*([^{}@]+)\{/g)) {
    for (const one of selector.split(",")) assert.match(one.trim(), /^(\.retroRoot )?\.almanac/, one);
  }
});

test("the pages stand in the site's shell, and a Finnish page has Finnish words around it", () => {
  const { AlmanacShell } = load("components/almanac/shell.js");
  const user = { username: "demo", role: "admin" };
  const show = (t, href, currentPath) => render(AlmanacShell, { t, href, currentPath, user, title: "T", children: "x" });
  const english = show(en, (path) => path, "/");
  assert.match(english, /class="shell"/);
  assert.match(english, /href="\/" class="navLink" data-active="true" aria-current="page">Now</);
  const finnish = show(fi, (path) => `${path}?lang=fi`, "/runs/changes");
  assert.match(finnish, /<div class="shell" lang="fi">/);
  assert.match(finnish, /href="\/runs\/changes\?lang=fi" class="navLink" data-active="true" aria-current="page">Historia</);
  assert.equal(finnish.match(/aria-current="page"/g).length, 1);
  assert.match(finnish, /href="\/runs" class="navLink"/);
  assert.doesNotMatch(finnish, />(Skip to content|Sign Out|Menu|Jump to a page)</);
  const { navGroupsForUser, paletteEntriesForUser } = load("lib/nav-model.js");
  for (const group of navGroupsForUser(user)) assert.ok(fi.shell.sections[group.label], group.label);
  for (const entry of paletteEntriesForUser(user)) {
    assert.ok(fi.shell.sections[entry.section], entry.section);
    assert.ok(fi.shell.pages[entry.href], entry.href);
  }
});
