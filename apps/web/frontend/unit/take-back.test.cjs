"use strict";
// Taking an import back: the button on the result page, what a taken-back run
// and a refused run offer, and the notice before a file that can't be taken back.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const Module = require("node:module");

const FRONTEND = path.resolve(__dirname, "..");
const req = Module.createRequire(path.join(FRONTEND, "package.json"));
const esbuild = req("esbuild");
const React = req("react");
const { renderToStaticMarkup } = req("react-dom/server");

function load(rel, stubs = {}) {
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "jsx",
    format: "cjs",
    jsx: "automatic",
    sourcefile: filename
  });
  const mod = new Module(filename, module);
  mod.filename = filename;
  mod.paths = Module._nodeModulePaths(path.join(FRONTEND, "app"));
  const origLoad = Module._load;
  Module._load = function (request, parent, isMain) {
    if (parent === mod && stubs[request]) return stubs[request];
    if (parent === mod && request.startsWith("react")) return req(request);
    return origLoad.call(this, request, parent, isMain);
  };
  try {
    mod._compile(code, filename);
  } finally {
    Module._load = origLoad;
  }
  return mod.exports;
}

const Link = ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children);
const view = load("components/take-back.js", { "next/link": { __esModule: true, default: Link } });
const render = (Component, props) => renderToStaticMarkup(React.createElement(Component, props));

test("a taken-back run offers to bring it back, but not to a reader", () => {
  const run = { run_id: "r1", taken_back: true, can_bring_back: true };
  const html = render(view.TakenBackNotice, { run, canChange: true });
  assert.match(html, /Taken back/);
  assert.match(html, /action="\/runs\/r1\/bring-back"/);
  // Where a refusal's "Take back that import" ends: the next step is there.
  assert.match(html, /href="\/upload#upload-account-transactions"[^>]*>Upload a file again/);
  assert.match(html, /name="request_id" value="[0-9a-f-]{36}"/);
  assert.doesNotMatch(render(view.TakenBackNotice, { run, canChange: false }), /<form/);
  assert.equal(render(view.TakenBackNotice, { run: { taken_back: false }, canChange: true }), "");
});

test("a refused run names the import in the way and offers to take it back", () => {
  const blockedBy = { run_id: "r1", file_name: "export.csv", can_take_back: true };
  const html = render(view.BlockedByNotice, { blockedBy, canChange: true });
  assert.match(html, /export\.csv/);
  assert.match(html, /action="\/runs\/r1\/take-back"/);
  assert.match(html, /Take back that import/);
});

test("the run page says who did what, and when that was not kept", () => {
  const at = "2026-12-24T10:00:00Z";
  const taken = { seq: 2, action: "taken_back", actor: "ada", at };
  const known = { created_at: at, changes: [{ seq: 1, action: "imported", actor: "ada", at }, taken] };
  assert.match(render(view.ImportChangeList, { run: known }), /Taken back .* by ada/);
  assert.match(
    render(view.ImportChangeList, { run: { created_at: at, changes: [taken] } }),
    /Who did it was not kept then/
  );
});

test("each History link names its file", async () => {
  const at = "2026-12-24T10:00:00Z";
  const entry = { run_id: "r1", seq: 1, action: "imported", at, file_name: "export.csv", actor: "ada" };
  const page = load("app/runs/changes/page.js", {
    "next/link": { __esModule: true, default: Link },
    "@/components/app-shell": { AppShell: ({ children }) => children },
    "@/components/take-back": view,
    "@/components/own-accounts": { ownAccountError: () => "", ownAccountHistory: () => [] },
    "@/lib/backend": {
      getCurrentUser: async () => ({ role: "admin" }),
      getOwnAccounts: async () => ({ questions: [], answers: [] }),
      getImportHistory: async () => [
        { ...entry, can_take_back: true },
        { ...entry, run_id: "r2", file_name: "other.csv", can_bring_back: true },
        { ...entry, run_id: "r3", note: "None of this file's rows count." }
      ]
    }
  });
  const html = renderToStaticMarkup(await page.default({ searchParams: {} }));
  assert.match(html, /aria-label="Take back export\.csv"/);
  assert.match(html, /aria-label="Bring back other\.csv"/);
  assert.match(html, /None of this file&#x27;s rows count\./);
});

test("the preview says beforehand that a file can't be taken back", () => {
  const { DryRunPreview } = load("components/dry-run-preview.js");
  const notice = "This kind of import can't be taken back yet.";
  assert.match(render(DryRunPreview, { preview: { take_back_notice: notice } }), /taken back yet/);
  assert.doesNotMatch(render(DryRunPreview, { preview: { take_back_notice: null } }), /taken back/);
});

test("the proxy sends the id of the click and shows a refusal", async () => {
  const sent = [];
  let answer = { response: { ok: true, status: 200 }, data: { figures_updated: true } };
  const { changeImport } = load("lib/import-change.js", {
    "@/lib/backend": {
      backendJsonRequest: async (...args) => (sent.push(args), answer)
    },
    "@/lib/redirect": { redirectTo: (location) => location }
  });
  const request = () =>
    new Request("http://web/runs/r1/take-back", {
      method: "POST",
      body: new URLSearchParams({ request_id: "click" })
    });
  assert.equal(await changeImport(request(), "r1", "take-back"), "/runs/r1?notice=taken-back");
  assert.equal(sent[0][1], "/runs/{run_id}/take-back");
  assert.deepEqual(sent[0][2].body, { request_id: "click" });
  answer = { response: { ok: false, status: 400 }, error: { blocked_by_run_id: "r2" } };
  assert.equal(
    await changeImport(request(), "r1", "bring-back"),
    "/runs/r1?error=bring-back-refused&blocked_by=r2"
  );
  answer = { response: { ok: false, status: 409 }, error: { detail: "x" } };
  assert.equal(await changeImport(request(), "r1", "take-back"), "/runs/r1?error=already-changed");
});

test("the take-back page describes the rows and totals of the other kinds", () => {
  const { ImportChangeFigures } = load("components/import-change-figures.js", {
    "@/lib/format": { formatMoney: (value, currency) => `${value} ${currency}` }
  });
  const preview = {
    rows_changed: 1,
    rows_replaced: 1,
    rows_unchanged: 2,
    months: [],
    headline: [{ label: "Budget for 2026-12", before: "730", after: "640", currency: "EUR" }]
  };
  const html = render(ImportChangeFigures, { preview, takeBack: true });
  assert.match(html, /1 row goes away\. 1 row changes to another file&#x27;s value\./);
  assert.match(html, /2 rows stay as they are, because another file has them too\./);
  assert.match(html, /Budget for 2026-12: 730 EUR → 640 EUR/);
  assert.match(
    render(ImportChangeFigures, { preview: { rows_changed: 2, months: [] } }),
    /2 rows come back\.<\/p><p>The totals stay the same\./
  );
});

test("a result says what its rows did to other files", () => {
  const outcome = { messages: ["1 row replaces values from a.csv."] };
  assert.match(render(view.FileOutcome, { outcome }), /replaces values from a\.csv/);
  assert.equal(render(view.FileOutcome, { outcome: null }), "");
});

test("after taking back another kind, uploading goes to the upload page", () => {
  const run = { run_id: "r1", taken_back: true, can_bring_back: true, header: ["budget_name"] };
  assert.match(render(view.TakenBackNotice, { run, canChange: true }), /href="\/upload"/);
});

test("a past month says which taken-back file its figures were saved with", () => {
  const { TakenBackFigures } = load("components/as-of-history.js", {
    "@/components/state-panel": {
      StatePanel: ({ title, children }) => React.createElement("div", null, title, children)
    },
    "@/lib/format": { formatDay: String, formatMonth: String }
  });
  const read = (...files) => ({ snapshot: { taken_back_files: files } });
  assert.match(
    render(TakenBackFigures, { reads: { a: read("x.csv"), b: read("x.csv") } }),
    /saved while x\.csv counted\. It has since been taken back\./
  );
  assert.match(
    render(TakenBackFigures, { reads: { a: read("x.csv"), b: read("y.csv") } }),
    /x\.csv and y\.csv counted\. They have since been taken back\./
  );
  assert.equal(render(TakenBackFigures, { reads: { a: read(), b: { snapshot: null } } }), "");
});

test("without imported loans the debt ratio is named as unknown", () => {
  const { NoLoansCard, missingDebtRatio } = load("components/no-loans.js");
  assert.equal(missingDebtRatio([{ ratio_name: "housing_to_income" }]), true);
  assert.equal(missingDebtRatio([{ ratio_name: "debt_service_ratio" }]), false);
  assert.equal(missingDebtRatio([]), false);
  assert.match(render(NoLoansCard, {}), /No loans are imported, so this is not known\./);
});
