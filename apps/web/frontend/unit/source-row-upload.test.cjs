"use strict";
// HLA1587 behavioural coverage for uploading from a row on /sources. The REAL
// modules are compiled in memory with esbuild; only the network edge
// (backendRequest / fetch), the app shell and the Next router are replaced.
// NOT covered here: dialog opening, router.refresh, focus (browser only).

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
    .replace(/<!-- -->/g, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ")
    .trim();
const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const csv = (name = "bank.csv", body = "a,b\n1,2\n") => new File([body], name, { type: "text/csv" });

const RUN = {
  run_id: "run-new",
  source_name: "october-export",
  dataset_name: "account_transactions",
  file_name: "bank.csv",
  row_count: 2,
  status: "landed",
  passed: true,
  issues: [],
};
const PROMOTED = { facts_loaded: 2, marts_refreshed: [], publication_keys: [], skipped: false, skip_reason: null };

// ---------------------------------------------------------------- BFF results

async function post(backendRequest, { accept = "application/json" } = {}) {
  const { proxyUploadRequest } = load("lib/upload-route.js", { "@/lib/backend": { backendRequest } });
  const body = new FormData();
  body.set("file", csv());
  body.set("source_asset_id", "bank_a");
  body.set("source_name", "october-export");
  const request = new Request("http://web.test/upload/configured-csv", {
    method: "POST",
    headers: { accept, cookie: "session=abc" },
    body,
  });
  return proxyUploadRequest(request, {
    backendPath: "/ingest/configured-csv",
    failureCode: "configured-upload-failed",
  });
}

const rejected = (code) => ({
  run: { ...RUN, status: "rejected", passed: false, issues: [{ code, message: `issue ${code}` }] },
});

const EMPTY_RUN = { ...RUN, row_count: 0 };

const BFF_CASES = [
  ["landed", 201, "landed", 201, () => json({ run: RUN, promotion: PROMOTED }, 201)],
  ["unknown row count", 201, "landed", 201, () => json({ run: { ...RUN, row_count: null } }, 201)],
  ["empty file", 201, "empty", 201, () => json({ run: EMPTY_RUN, promotion: PROMOTED }, 201)],
  ["validation rejection", 400, "rejected", 400, () => json({ run: { ...rejected("type_mismatch").run, row_count: 0 } }, 400)],
  ["duplicate", 409, "duplicate", 409, () => json(rejected("duplicate_file"), 409)],
  ["signed out", 401, "refused", 401, () => json({ detail: "Authentication required." }, 401)],
  ["CSRF/role", 403, "refused", 403, () => json({}, 403)],
  ["archived source", 400, "refused", 400, () => json({ detail: "Source asset is archived: bank_a" }, 400)],
  ["request validation", 422, "refused", 422, () => json({ detail: [{ msg: "bad", loc: ["body"] }] }, 422)],
  ["error after landing", 400, "unconfirmed", 502, () => json({ error: "promotion blew up" }, 400)],
  ["server error", 500, "unconfirmed", 502, () => new Response("Internal Server Error", { status: 500 })],
  ["success without a run", 201, "unconfirmed", 502, () => json({}, 201)],
  ["success that is not JSON", 200, "unconfirmed", 502, () => new Response("<html>")],
  ["API unreachable", 0, "unconfirmed", 502, () => { throw new TypeError("fetch failed"); }],
];

for (const [name, , outcome, status, respond] of BFF_CASES) {
  test(`BFF result: ${name} -> ${outcome}, always with a message`, async () => {
    const response = await post(async () => respond());
    assert.equal(response.status, status);
    const result = await response.json();
    assert.equal(result.outcome, outcome);
    assert.equal(typeof result.message, "string");
    assert.ok(result.message.trim().length > 0);
    if (outcome === "unconfirmed") {
      assert.match(result.message, /may or may not have been ingested/);
      assert.equal(result.run, null);
    }
  });
}

test("BFF forwards the source asset, source name, file and session unchanged", async () => {
  let seen;
  await post(async (backendPath, options) => {
    seen = { backendPath, options };
    return json({ run: RUN, promotion: PROMOTED }, 201);
  });
  assert.equal(seen.backendPath, "/ingest/configured-csv");
  assert.equal(seen.options.method, "POST");
  assert.equal(seen.options.cookieHeader, "session=abc");
  assert.equal(seen.options.body.get("source_asset_id"), "bank_a");
  assert.equal(seen.options.body.get("source_name"), "october-export");
  assert.equal(seen.options.body.get("file").name, "bank.csv");
});

test("BFF empty outcome keeps the run and qualification", async () => {
  const result = await (await post(async () => json({ run: EMPTY_RUN, promotion: PROMOTED }, 201))).json();
  assert.equal(result.outcome, "empty");
  assert.equal(result.message, "bank.csv has no data rows.");
  assert.equal(result.run.run_id, "run-new");
  assert.equal(result.run.row_count, 0);
  assert.equal(result.qualification, null);
  const skipped = { ...PROMOTED, skipped: true, skip_reason: "no package" };
  const qualified = await (await post(async () => json({ run: EMPTY_RUN, promotion: skipped }, 201))).json();
  assert.equal(qualified.outcome, "empty");
  assert.match(qualified.qualification, /Reporting was not updated/);
});

test("BFF keeps the qualification when a landed file did not reach reporting", async () => {
  const skipped = { ...PROMOTED, skipped: true, skip_reason: "source asset does not define a transformation package" };
  const qualified = await (await post(async () => json({ run: RUN, promotion: skipped }, 201))).json();
  assert.equal(qualified.outcome, "landed");
  assert.match(qualified.qualification, /Reporting was not updated: source asset does not define/);
  const silent = await (await post(async () => json({ run: RUN }, 201))).json();
  assert.match(silent.qualification, /did not report a promotion/);
  const clean = await (await post(async () => json({ run: RUN, promotion: PROMOTED }, 201))).json();
  assert.equal(clean.qualification, null);
});

test("form posts from /upload still redirect", async () => {
  const landed = await post(async () => json({ run: RUN }, 201), { accept: "text/html,*/*" });
  assert.equal(landed.status, 303);
  assert.equal(landed.headers.get("location"), "/ingest-summary/run-new");
  const failed = await post(async () => json(rejected("type_mismatch"), 400), { accept: "text/html,*/*" });
  assert.match(failed.headers.get("location"), /^\/upload\?error=configured-upload-failed&feedback=/);
});

// ----------------------------------------------------------------- controller

const upload = load("lib/source-upload.js");
const READY = { ready: true, issues: [], row_count: 2, target: { source_asset_id: "bank_a" } };

function controllerWith({ dryRun = () => json({ preview: READY }), ingest = () => json({ outcome: "landed", message: "Landed 2 rows.", run: RUN }) } = {}) {
  const calls = { dryRun: [], ingest: [] };
  const fetchImpl = async (url, options) => {
    if (url === "/upload/dry-run") {
      calls.dryRun.push(options);
      return dryRun(calls.dryRun.length, options);
    }
    assert.equal(url, "/upload/configured-csv");
    calls.ingest.push(options);
    return ingest(calls.ingest.length, options);
  };
  return { calls, controller: upload.createSourceUploadController({ sourceAssetId: "bank_a", fetchImpl }) };
}

test("retrying a preview never ingests; confirming ingests the previewed file once", async () => {
  const { calls, controller } = controllerWith();
  const file = csv();
  controller.selectFile(file);
  assert.equal(await controller.confirm(), null, "no confirm before a preview");
  await controller.preview();
  await controller.preview();
  assert.equal(calls.dryRun.length, 2);
  assert.equal(calls.ingest.length, 0);

  controller.setSourceName("  october-export ");
  const [first, second] = await Promise.all([controller.confirm(), controller.confirm()]);
  assert.equal(first.outcome, "landed");
  assert.equal(second, null, "double click is one submission");
  assert.equal(await controller.confirm(), null, "a spent preview cannot be confirmed again");
  await controller.preview();
  assert.equal(calls.ingest.length, 1);
  assert.equal(calls.dryRun.length, 2, "no file left to preview");

  const sent = calls.ingest[0];
  assert.equal(sent.headers.accept, "application/json");
  assert.equal(sent.body.get("source_asset_id"), "bank_a");
  assert.equal(sent.body.get("source_name"), "october-export");
  assert.equal(await sent.body.get("file").text(), await file.text());
  assert.equal(calls.dryRun[0].body.get("source_asset_id"), "bank_a");
  assert.equal(calls.dryRun[0].body.get("upload_path"), "/upload/configured-csv");
});

test("nothing can be previewed or swapped while a submission is in flight", async () => {
  let release;
  const { calls, controller } = controllerWith({ ingest: () => new Promise((resolve) => { release = resolve; }) });
  const file = csv();
  controller.selectFile(file);
  await controller.preview();
  const pending = controller.confirm();
  await controller.preview();
  controller.selectFile(csv("other.csv"));
  assert.equal(controller.getState().phase, "submitting");
  assert.equal(controller.getState().file, file);
  assert.equal(calls.dryRun.length, 1);
  release(json({ outcome: "landed", message: "ok", run: RUN }));
  await pending;
  assert.equal(calls.ingest.length, 1);
});

test("a preview that finishes after the file changed is ignored", async () => {
  let release;
  const { controller } = controllerWith({ dryRun: () => new Promise((resolve) => { release = resolve; }) });
  controller.selectFile(csv("first.csv"));
  const stale = controller.preview();
  controller.selectFile(csv("second.csv"));
  release(json({ preview: READY }));
  await stale;
  assert.equal(controller.getState().preview, null);
  assert.equal(controller.canConfirm(), false);
});

test("previews with issues, for another source, or without a source name cannot be confirmed", async () => {
  const bad = controllerWith({ dryRun: () => json({ preview: { ...READY, ready: false, issues: [{ code: "x" }] } }) });
  bad.controller.selectFile(csv());
  await bad.controller.preview();
  assert.equal(await bad.controller.confirm(), null);

  const other = controllerWith({ dryRun: () => json({ preview: { ...READY, target: { source_asset_id: "bank_b" } } }) });
  other.controller.selectFile(csv());
  await other.controller.preview();
  assert.match(other.controller.getState().error, /different source/);
  assert.equal(await other.controller.confirm(), null);

  const unnamed = controllerWith();
  unnamed.controller.selectFile(csv());
  await unnamed.controller.preview();
  unnamed.controller.setSourceName("  ");
  assert.equal(await unnamed.controller.confirm(), null);
  assert.equal(bad.calls.ingest.length + other.calls.ingest.length + unnamed.calls.ingest.length, 0);
});

test("preview failures always show a message", async () => {
  for (const [respond, expected] of [
    [() => json({ error: "Session expired" }, 401), /Session expired/],
    [() => new Response("<html>", { status: 502 }), /Dry-run preview failed/],
    [() => json({ preview: null }), /did not return any data/],
  ]) {
    const { controller } = controllerWith({ dryRun: respond });
    controller.selectFile(csv());
    await controller.preview();
    assert.match(controller.getState().error, expected);
    assert.equal(controller.getState().phase, "idle");
  }
});

test("an unconfirmed upload blocks another one until history was checked", async () => {
  const { calls, controller } = controllerWith({ ingest: () => { throw new TypeError("connection reset"); } });
  controller.selectFile(csv());
  await controller.preview();
  const result = await controller.confirm({ latestRunId: "run-old" });
  assert.equal(result.outcome, "unconfirmed");
  assert.match(result.message, /check run history/);
  assert.equal(controller.getState().baselineRunId, "run-old");

  controller.selectFile(csv());
  await controller.preview();
  assert.equal(await controller.confirm(), null);
  assert.equal(calls.ingest.length, 1);
  controller.acknowledgeHistory();
  await controller.confirm();
  assert.equal(calls.ingest.length, 2);
});

test("results without an outcome, message or run are never reported as landed", () => {
  for (const payload of [null, {}, { outcome: "toString" }, { outcome: "landed", message: "ok" }]) {
    const result = upload.normalizeUploadOutcome(payload);
    assert.equal(result.outcome, "unconfirmed");
    assert.match(result.message, /may or may not/);
  }
  for (const outcome of ["rejected", "duplicate", "refused"]) {
    assert.ok(upload.normalizeUploadOutcome({ outcome }).message.length > 0, outcome);
  }
});

// ------------------------------------------------------------------- the row

const router = { "next/navigation": { useRouter: () => ({ refresh() {} }), redirect() { throw new Error("redirect"); } } };

// Render the real component with the controller parked in a given state.
function renderRow(state, props) {
  const { controller } = controllerWith();
  const full = { ...controller.getState(), ...state };
  const { SourceRowUpload } = load("components/source-row-upload.js", {
    ...router,
    "@/lib/source-upload": {
      ...upload,
      sourceUploadController: () => ({ ...controller, getState: () => full }),
    },
  });
  return markup(SourceRowUpload, props);
}

function markup(SourceRowUpload, props) {
  return renderToStaticMarkup(
    React.createElement(SourceRowUpload, {
      sourceAssetId: "bank_a",
      sourceLabel: "Bank A",
      renderId: "render-2",
      latestRunId: "run-old",
      freshnessState: "overdue",
      coveredThrough: "2026-09-30",
      ...props,
    }),
  );
}

const LANDED = { outcome: "landed", message: "Landed 2 rows from bank.csv.", qualification: "Reporting was not updated: x.", detail: null, run: RUN, issues: [] };

test("malformed success responses keep the history warning and never render a success banner", () => {
  for (const payload of [
    { outcome: ["landed"], message: "Landed." },
    { outcome: "landed", run: { run_id: [] } },
    { outcome: "empty", run: { run_id: "   " } },
  ]) {
    const outcome = upload.normalizeUploadOutcome(payload);
    const html = renderRow({ outcome });
    assert.doesNotMatch(html, /successBanner/);
    assert.match(html, /check run history/);
    assert.doesNotMatch(html, /href="\/runs\//);
    assert.equal(outcome.outcome, "unconfirmed");
  }
});

test("a passed upload with no rows shows a warning and links to the recorded run", async () => {
  const response = await post(async () => json({
    run: { ...EMPTY_RUN, file_name: null },
    promotion: PROMOTED,
  }, 201));
  const outcome = upload.normalizeUploadOutcome(await response.json());
  const html = renderRow({ outcome });
  assert.match(html, /class="warnText">The file has no data rows\.<\/div>/);
  assert.match(html, /href="\/runs\/run-new"/);
  assert.doesNotMatch(html, /successBanner/);
});

test("the row claims an update only once the server's row shows this run", () => {
  assert.match(renderRow({ outcome: LANDED, awaitedRender: "render-2" }), /Refreshing this row/);
  const old = renderRow({ outcome: LANDED, awaitedRender: "render-1" });
  assert.match(old, /does not show this upload as its latest run yet/);
  assert.match(old, /Refresh row/);
  assert.doesNotMatch(old, /Row updated/);
  // Same component state, new server props: the text follows the props.
  const fresh = renderRow({ outcome: LANDED, awaitedRender: "render-1" }, { latestRunId: "run-new", freshnessState: "current" });
  assert.match(fresh, /Row updated from run history/);
  assert.doesNotMatch(fresh, /Refresh row/);
});

test("the row shows the qualification, and says when the source is still late", () => {
  const html = renderRow({ outcome: LANDED, awaitedRender: "render-1" }, { latestRunId: "run-new" });
  assert.match(html, /Landed 2 rows from bank.csv/);
  assert.match(html, /Reporting was not updated: x\./);
  assert.match(html, /still overdue\. Covered through 2026-09-30/);
});

test("after an unconfirmed upload the row reports what history shows", () => {
  const outcome = upload.normalizeUploadOutcome(null);
  const state = { outcome, awaitedRender: "render-1", baselineRunId: "run-old", needsHistoryCheck: true };
  assert.match(renderRow(state), /no new run for this source so far/);
  assert.match(renderRow(state, { latestRunId: "run-new" }), /now shows a newer run/);

  // The dialog, which the row opens on document.body, offers the way out.
  const { controller } = controllerWith();
  const parked = { ...controller.getState(), ...state };
  const { SourceUploadDialog } = load("components/source-row-upload.js", router);
  const dialog = text(
    renderToStaticMarkup(
      React.createElement(SourceUploadDialog, {
        controller: { ...controller, getState: () => parked },
        sourceLabel: "Bank A",
        result: "RESULT",
      }),
    ),
  );
  assert.match(dialog, /RESULT.*I checked history, allow another upload/);
});

test("a remounted row still shows the result, qualification and history lock", async () => {
  // router.refresh() rebuilds the page, so the row that shows the result is a
  // new instance. Only the document-level controller carries it over.
  globalThis.window = {};
  try {
    const cache = new Map();
    const { SourceRowUpload } = load("components/source-row-upload.js", router, cache);
    const { sourceUploadController } = load("lib/source-upload.js", {}, cache);
    const replies = [
      () => json({ outcome: "landed", message: "Landed 2 rows.", qualification: "Reporting was not updated: x.", run: RUN }),
      () => { throw new TypeError("connection reset"); },
    ];
    const controller = sourceUploadController("bank_a", {
      fetchImpl: async (url) => (url === "/upload/dry-run" ? json({ preview: READY }) : replies.shift()()),
    });
    const upload = async () => {
      controller.selectFile(csv());
      await controller.preview();
      controller.setOpen(true);
      await controller.confirm({ latestRunId: "run-old" });
    };

    // The Recover list opens this same controller's dialog.
    const { SourceUploadButton } = load("components/source-row-upload.js", router, cache);
    SourceUploadButton({ sourceAssetId: "bank_a", sourceLabel: "Bank A" }).props.onClick();
    assert.equal(controller.getState().isOpen, true);
    controller.rendered("render-1");
    await upload();
    assert.equal(controller.getState().isOpen, false, "a landed upload closes the dialog");
    assert.match(markup(SourceRowUpload, { renderId: "render-1" }), /Landed 2 rows.*Refreshing this row/);
    assert.equal(controller.takeReturnToRow(), false, "not before the row was re-read");
    controller.rendered("render-2");
    assert.equal(controller.takeReturnToRow(), true);
    assert.equal(controller.takeReturnToRow(), false, "focus returns once");
    const after = markup(SourceRowUpload, { renderId: "render-2", latestRunId: "run-new", freshnessState: "current" });
    assert.match(after, /Landed 2 rows.*Reporting was not updated: x\..*Row updated from run history/);
    assert.doesNotMatch(markup(SourceRowUpload, { sourceAssetId: "bank_b" }), /Landed|may or may not/);

    await upload();
    assert.equal(controller.getState().isOpen, true, "an unknown result keeps the dialog open");
    controller.leave();
    assert.equal(controller.getState().needsHistoryCheck, true, "leaving the page keeps the lock");
    controller.acknowledgeHistory();
    controller.leave();
    assert.equal(controller.getState().outcome, null);
  } finally {
    delete globalThis.window;
  }
});

// ------------------------------------------------------------- the real page

const ASSET = { source_asset_id: "bank_a", enabled: true, archived: false };
const DAY = 86400000;
const OLD = { run_id: "run-old", source_name: "september-export" };

async function renderPage({ assets, datasets, runs = [OLD, { ...RUN }] }) {
  const { default: SourcesPage } = load("app/sources/page.js", {
    ...router,
    "@/components/app-shell": { AppShell: ({ children }) => React.createElement("main", null, children) },
    "@/lib/backend": {
      getCurrentUser: async () => ({ role: "operator" }),
      getSourceFreshness: async () => datasets,
      getRuns: async () => runs,
      getSourceAssets: assets,
    },
  });
  return renderToStaticMarkup(await SourcesPage());
}

const dataset = (patch = {}) => ({
  source_asset_id: "bank_a",
  dataset_name: "household_account_transactions",
  name: "Bank A",
  latest_run_id: "run-old",
  status: "landed",
  landed_at: new Date(Date.now() - 40 * DAY).toISOString(),
  freshness_state: "overdue",
  covered_through: null,
  ...patch,
});

test("a stale row uploads in place instead of linking to /upload#...", async () => {
  const html = await renderPage({ assets: async () => [ASSET], datasets: [dataset()] });
  assert.match(html, /aria-label="Upload file for Bank A"/);
  assert.match(html, /aria-label="Upload for Bank A"/);
  assert.doesNotMatch(html, /\/upload#/);
  assert.match(text(html), /40d ago — stale/);
});

test("re-reading the page moves every cell of the row to the new run", async () => {
  const landedAt = new Date().toISOString();
  const html = await renderPage({
    assets: async () => [ASSET],
    datasets: [dataset({ latest_run_id: "run-new", landed_at: landedAt })],
  });
  assert.match(text(html), /Fresh/);
  assert.match(html, /href="\/runs\/run-new"/);
  assert.match(html, /october-export/);
  assert.doesNotMatch(html, /run-old|september-export/);
  assert.ok(html.includes(new Date(landedAt).toLocaleDateString("en-GB")));
});

test("a rejected upload does not turn the row fresh", async () => {
  const html = await renderPage({
    assets: async () => [ASSET],
    datasets: [dataset({ latest_run_id: "run-new", status: "rejected", landed_at: new Date().toISOString() })],
  });
  assert.match(text(html), /Latest run rejected/);
  assert.doesNotMatch(text(html), /\bFresh\b/);
});

test("no upload is offered unless the catalog lists the source as active", async () => {
  for (const [assets, reason] of [
    [async () => { throw new Error("Backend request failed"); }, /source catalog could not be read/],
    [async () => [], /not an active source in the catalog/],
    [async () => [{ ...ASSET, source_asset_id: "bank_b" }], /not an active source in the catalog/],
    [async () => [{ ...ASSET, archived: true }], /not an active source in the catalog/],
    [async () => [{ ...ASSET, enabled: false }], /source is disabled/],
    [async () => [{ source_asset_id: "bank_a" }], /Upload unavailable/],
    [async () => [{ source_asset_id: "bank_a", enabled: true }], /not an active source/],
  ]) {
    const html = await renderPage({ assets, datasets: [dataset()] });
    assert.match(text(html), reason);
    assert.doesNotMatch(html, /Upload file for|Upload for/);
  }
});
