"use strict";
// The Review page must read the column names the reports publish: the reason
// for an unusual transaction, the name and amount of an upcoming cost, and a
// category list whose options carry the category id.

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

function compile(rel, stubs) {
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "jsx",
    format: "cjs",
    jsx: "automatic",
    sourcefile: filename,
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

const rows = (value) => async () => value;

const { default: ReviewPage } = compile("app/review/page.js", {
  "@/components/app-shell": { AppShell: ({ children }) => React.createElement("div", null, children) },
  "@/components/attention-items": { AttentionPill: () => null, AttentionTitle: () => null },
  "@/components/own-accounts": {
    OwnAccountChanged: () => null,
    OwnAccountResult: () => null,
    OwnAccountSection: () => null,
    ownAccountError: () => "",
  },
  "@/components/forget-drafts": { ForgetDrafts: () => null },
  "@/components/open-overlaps": { OpenOverlaps: () => null },
  "@/components/recount-notice": { RecountNotice: () => null },
  "@/components/responsive-table": compile("components/responsive-table.js", {
    "@/components/table-fold": compile("components/table-fold.js", {}),
  }),
  "@/lib/role": require("../lib/role.js"),
  "@/lib/backend": {
    getOpenOverlaps: rows({ files: [], waiting: [] }),
    getRecounts: rows([]),
    getOwnAccounts: rows({ questions: [], answers: [] }),
    getCurrentUser: rows({}),
    getAttentionItems: rows([]),
    getTransactionAnomalies: rows([
      {
        transaction_id: "t1",
        counterparty_name: "Example Grocer",
        amount: "-120.00",
        anomaly_type: "first_occurrence",
        anomaly_reason: "First transaction with this counterparty",
      },
    ]),
    getRecentLargeTransactions: rows([]),
    getUpcomingFixedCosts: rows([
      {
        contract_name: "Example Music",
        provider: "Example Provider",
        expected_amount: "9.99",
        expected_date: "2026-01-01",
      },
    ]),
    getCategoryDimension: rows([{ category_id: "groceries", display_name: "Groceries" }]),
  },
});

test("Review shows the reason, the cost's name and amount, and named categories", async () => {
  const html = renderToStaticMarkup(await ReviewPage({ searchParams: {} }));

  assert.match(html, /data-label="Reason"[^>]*><span[^>]*>First transaction with this counterparty</);
  assert.match(html, /data-primary="true"[^>]*><span[^>]*>Example Music</);
  assert.match(html, /data-label="Amount"[^>]*><span[^>]*>9\.99</);
  assert.match(html, /<option value="groceries">Groceries<\/option>/);
});
