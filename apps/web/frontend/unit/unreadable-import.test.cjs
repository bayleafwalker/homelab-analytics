"use strict";
// A stored file that cannot be read is no duplicate. The pages must say so, show
// how to put the file back, and offer taking the other import back last.
// The real pages, routes and lib run; only the API and the app shell are replaced.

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

// Compile a frontend module, following "@/" imports; `stubs` wins over disk.
function load(rel, stubs = {}, cache = new Map()) {
  if (cache.has(rel)) return cache.get(rel).exports;
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "jsx",
    jsx: "automatic",
    format: "cjs",
    sourcefile: filename,
  });
  const mod = new Module(filename, module);
  mod.filename = filename;
  mod.paths = Module._nodeModulePaths(path.dirname(filename));
  cache.set(rel, mod);
  const nodeRequire = Module.createRequire(filename);
  mod.require = (request) => {
    if (Object.hasOwn(stubs, request)) return stubs[request];
    if (request.startsWith("@/")) return load(`${request.slice(2)}.js`, stubs, cache);
    return nodeRequire(request);
  };
  mod._compile(code, filename);
  return mod.exports;
}

const text = (html) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");

// What the API answers, see tests/test_unreadable_imports.py.
const DETAIL =
  "Nothing was changed: the stored file of m05.csv, imported 24 Dec 2026, can't be read, so nobody can tell.";
const RUN = {
  source_name: "manual-upload",
  dataset_name: "account_transactions",
  raw_path: "raw",
  manifest_path: "manifest",
  sha256: "0",
  row_count: 1,
  created_at: "2026-12-24T10:00:00Z",
  header: [],
  issues: [],
  changes: []
};
const LOST = {
  ...RUN,
  run_id: "lost",
  file_name: "m05.csv",
  status: "landed",
  passed: true,
  taken_back: false,
  can_take_back: true,
  can_bring_back: false,
  file_unreadable: true
};
const OUT = {
  ...LOST,
  run_id: "out",
  file_name: "m08.csv",
  taken_back: true,
  can_take_back: false,
  can_bring_back: true,
  file_unreadable: false
};
const REFUSED = {
  ...RUN,
  run_id: "refused",
  file_name: "m09.csv",
  status: "rejected",
  passed: false,
  issues: [{ code: "unreadable_import", message: DETAIL, column: null, row_number: null }],
  blocked_by_run_id: "lost",
  blocked_reason: "unreadable"
};

function app(answers = {}, runs = [LOST, OUT, REFUSED]) {
  const getRun = async (id) => runs.find((run) => run.run_id === id);
  const stubs = {
    "next/link": {
      __esModule: true,
      default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children)
    },
    "next/navigation": {
      redirect: (to) => assert.fail(`redirected to ${to}`),
      notFound: () => assert.fail("not found")
    },
    "@/components/app-shell": {
      AppShell: ({ lede, children }) => React.createElement("main", null, lede, children)
    },
    "@/components/upload-detection-wizard": { UploadDetectionWizard: () => null },
    "@/components/attention-items": { AttentionItems: () => null },
    "@/lib/redirect": {
      redirectTo: (to) => new Response(null, { status: 303, headers: { location: to } })
    },
    "@/components/own-accounts": { OwnAccountNotice: () => null },
    "@/lib/backend": {
      getCurrentUser: async () => ({ role: "admin" }),
      getOwnAccounts: async () => ({ questions: [], answers: [] }),
      getOpenOverlaps: async () => ({ files: [], waiting: [] }),
      getImportHistory: async () => ({ entries: [], timezone: "UTC" }),
      getRun,
      getBlockingRun: async (id) => (id ? getRun(id) : null),
      ...Object.fromEntries(
        [
          "getSourceLineage",
          "getPublicationAudit",
          "getTransformationAudit",
          "getMonthlyCashflow",
          "getRecurringCostBaseline",
          "getAffordabilityRatios",
          "getAttentionItems",
          "getKnownAccounts",
          "getSourceAssets"
        ].map((name) => [name, async () => []])
      ),
      ...answers
    }
  };
  const cache = new Map();
  const page = async (rel, props) =>
    renderToStaticMarkup(await load(rel, stubs, cache).default(props));
  return {
    load: (rel) => load(rel, stubs, cache),
    run: (runId, searchParams = {}) => page("app/runs/[runId]/page.js", { params: { runId }, searchParams }),
    summary: (runId) => page("app/ingest-summary/[runId]/page.js", { params: { runId } }),
    change: (runId) => page("app/runs/[runId]/change/page.js", { params: { runId } }),
    upload: (searchParams) => page("app/upload/page.js", { searchParams })
  };
}

function assertSaysWhatHappened(html) {
  const shown = text(html);
  assert.doesNotMatch(shown, /Already imported in|count twice\. ?$|bookings would count twice\./);
  // One click must not remove an import that nothing is wrong with.
  assert.doesNotMatch(html, /action="\/runs\/[a-z]+\/take-back"/);
  const order = [
    /stored file of an earlier import, m05\.csv/,
    /copy the files from the old volume/,
    /restore the files from a backup/,
    /Last resort.*can't be undone/,
    /Take back, without a way to undo it/
  ].map((part) => shown.search(part));
  assert.ok(order.every((at) => at >= 0), `missing part: ${order}\n${shown}`);
  assert.deepEqual(order, [...order].sort((a, b) => a - b));
  assert.match(html, /href="[^"]*infra\/examples\/README\.md#coming-from-the-minio-example"/);
  assert.match(html, /href="\/runs\/lost\/change"/);
}

// The wizard and every card on /upload post a form to these routes.
async function uploadForm(route, status, body) {
  const site = app({ backendRequest: async () => Response.json(body, { status }) });
  const form = new FormData();
  form.set("file", new File(["a"], "m09.csv"));
  const response = await site
    .load(route)
    .POST(new Request("http://web/upload", { method: "POST", body: form }));
  const { searchParams } = new URL(response.headers.get("location"), "http://web");
  return site.upload(Object.fromEntries(searchParams));
}

test("upload page: refused before landing", async () => {
  assertSaysWhatHappened(
    await uploadForm("app/upload/account-transactions/route.js", 400, {
      detail: DETAIL,
      blocked_by_run_id: "lost",
      blocked_reason: "unreadable"
    })
  );
});

test("upload page: refused after landing, for a configured source", async () => {
  assertSaysWhatHappened(
    await uploadForm("app/upload/configured-csv/route.js", 400, { run: REFUSED })
  );
});

test("a real duplicate still names the import and offers to take it back", async () => {
  const site = app({}, [{ ...LOST, file_unreadable: false }, { ...REFUSED, blocked_reason: null }]);
  const html = await site.run("refused");
  assert.match(text(html), /Already imported in m05\.csv/);
  assert.match(html, /action="\/runs\/lost\/take-back"/);
  // The same import with its file gone: no longer one click.
  const lost = await app({}, [LOST, { ...REFUSED, blocked_reason: null }]).run("refused");
  assert.doesNotMatch(lost, /action="\/runs\/lost\/take-back"/);
});

test("run page and summary of a refused file", async () => {
  const html = await app().run("refused");
  assertSaysWhatHappened(html);
  // Nothing is wrong with the refused file itself.
  assert.doesNotMatch(html, /Upload corrected file/);
  assertSaysWhatHappened(await app().summary("refused"));
});

test("once the file is back, the refused run says to try again", async () => {
  const html = await app({}, [{ ...LOST, file_unreadable: false }, REFUSED]).run("refused");
  assert.match(text(html), /It can be read now: try again/);
  assert.doesNotMatch(html, /\/lost\/(take-back|change)"/);
});

async function bringBack(error, runs) {
  const site = app(
    { backendJsonRequest: async () => ({ response: { ok: false, status: 400 }, error }) },
    runs
  );
  const { changeImport } = site.load("lib/import-change.js");
  const response = await changeImport(
    new Request("http://web/x", { method: "POST", body: new URLSearchParams({ request_id: "c" }) }),
    "out",
    "bring-back"
  );
  const { searchParams } = new URL(response.headers.get("location"), "http://web");
  return site.run("out", Object.fromEntries(searchParams));
}

test("bringing back beside an unreadable import", async () => {
  assertSaysWhatHappened(
    await bringBack({ detail: DETAIL, blocked_by_run_id: "lost", blocked_reason: "unreadable" })
  );
});

test("bringing back an import whose own file is gone", async () => {
  const gone = { ...OUT, file_unreadable: true };
  const html = await bringBack({ detail: "x", blocked_reason: "unreadable" }, [gone]);
  const shown = text(html);
  assert.match(shown, /can't be brought back, because its stored file can't be read/);
  assert.match(shown, /copy the files from the old volume/);
  assert.doesNotMatch(shown, /The file is kept|Try again\./);
  assert.doesNotMatch(html, /\/out\/bring-back"/);
});

test("the page of an import whose file is gone does not take it back in one click", async () => {
  const html = await app().run("lost");
  assert.match(text(html), /stored file of this import can't be read/);
  assert.doesNotMatch(html, /action="\/runs\/lost\/take-back"/);
});

test("an unreadable import is not offered to be run again", async () => {
  const recovery = { retry_supported: true, retry_kind: "account_transactions" };
  const whole = { ...LOST, recovery, awaiting_reports: true, file_unreadable: false };
  assert.match(await app({}, [whole]).run("lost"), /action="\/runs\/lost\/retry"/);
  for (const awaiting_reports of [true, false]) {
    const site = app({}, [{ ...LOST, recovery, awaiting_reports }]);
    assert.doesNotMatch(await site.run("lost"), /\/lost\/retry"|Nothing is lost|Retry supported/);
    assert.doesNotMatch(await site.summary("lost"), /\/lost\/retry"|Nothing is lost/);
  }
});

test("the page before the change says it can't be undone", async () => {
  const preview = { rows_changed: 1, rows_unchanged: 0, months: [] };
  const site = app({ getImportChangePreview: async () => ({ preview, refusal: null }) });
  const html = await site.change("lost");
  const shown = text(html);
  assert.match(shown, /can't be undone unless the file is put back/);
  assert.doesNotMatch(shown, /The file is kept/);
  assert.ok(html.indexOf("README.md#coming") < html.indexOf('action="/runs/lost/take-back"'));
});

test("the dialog on Sources names the reason and does not suggest taking back", async () => {
  const { proxyUploadRequest } = app({
    backendRequest: async () => Response.json({ run: REFUSED }, { status: 400 })
  }).load("lib/upload-route.js");
  const { createSourceUploadController, submitUpload } = app().load("lib/source-upload.js");
  const outcome = await submitUpload({
    file: new File(["a"], "m09.csv"),
    uploadPath: "/upload/configured-csv",
    sourceAssetId: "bank",
    sourceName: "bank",
    fetchImpl: (url, options) =>
      proxyUploadRequest(new Request(`http://web${url}`, options), { failureCode: "x" })
  });
  const controller = createSourceUploadController({ sourceAssetId: "bank" });
  const { SourceRowUpload } = load("components/source-row-upload.js", {
    "next/link": {
      __esModule: true,
      default: ({ href, children }) => React.createElement("a", { href }, children)
    },
    "next/navigation": { useRouter: () => ({ refresh() {} }) },
    "react-dom": { createPortal: (node) => node },
    "@/components/dry-run-preview": { DryRunPreview: () => null },
    "@/lib/source-upload": {
      describeRowUpdate: () => null,
      sourceUploadController: () => ({
        ...controller,
        getState: () => STATE,
        subscribe: () => () => {}
      })
    }
  });
  const STATE = { ...controller.getState(), outcome };
  const html = renderToStaticMarkup(
    React.createElement(SourceRowUpload, { sourceAssetId: "bank", sourceLabel: "Bank" })
  );
  const shown = text(html);
  assert.match(shown, /not imported, because the stored file of an earlier import can't be read/);
  assert.match(shown, /m05\.csv/);
  assert.match(html, /href="\/runs\/lost">Open the import whose stored file can&#x27;t be read/);
  assert.doesNotMatch(shown, /to take it back/);
});

test("the page before bringing back names the unreadable import, without a one-click take-back", async () => {
  const site = app({
    getImportChangePreview: async () => ({
      preview: null,
      refusal: DETAIL,
      blockedByRunId: "lost",
      blockedReason: "unreadable"
    })
  });
  const html = await site.change("out");
  assert.match(text(html), /stored file of an earlier import, m05\.csv ?, can't be read/);
  assert.doesNotMatch(html, /action="\/runs\/lost\/take-back"/);
});

test("a lost budget file that was never loaded is not said to be in the figures", async () => {
  const budget = { ...LOST, header: ["budget_name", "category_id"] };
  const shown = text(await app({}, [budget]).run("lost"));
  assert.match(shown, /can't be read\. None of its rows are in your figures/);
  assert.doesNotMatch(shown, /still in your figures|account imports may be refused/);
});
