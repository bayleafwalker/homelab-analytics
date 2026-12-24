// Acceptance: every upload ends in a truthful result in the web app: done,
// already imported, not imported, saved but not in reports, or unknown.
// API shape assumed: run objects carry `awaiting_reports` and `failure_cause`;
// a repeat carries `existing_run`; GET /runs?sha256= finds a file's runs.
// The JSON outcome for "saved but not in reports" is "saved".

const test = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const Module = require("node:module");

const FRONTEND = path.resolve(__dirname, "..");
const req = Module.createRequire(path.join(FRONTEND, "package.json"));
const esbuild = req("esbuild");
const React = req("react");
const { renderToStaticMarkup } = req("react-dom/server");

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
    if (request.startsWith(".")) {
      const target = path.relative(FRONTEND, path.resolve(path.dirname(filename), request));
      return load(`${target}.js`, stubs, cache);
    }
    return nodeRequire(request);
  };
  mod._compile(code, filename);
  return mod.exports;
}

const text = (html) =>
  html
    .replace(/<!-- -->/g, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;|&apos;/g, "'")
    .replace(/’/g, "'")
    .replace(/\s+/g, " ")
    .trim();
const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const BYTES = "a,b\n1,2\n";
const SHA = crypto.createHash("sha256").update(BYTES).digest("hex");

const DONE = {
  run_id: "run-first",
  source_name: "t",
  dataset_name: "account_transactions",
  file_name: "bank.csv",
  row_count: 2,
  status: "landed",
  passed: true,
  issues: [],
  sha256: SHA,
  awaiting_reports: false,
  failure_cause: null,
};
const saved = (cause) => ({ ...DONE, awaiting_reports: true, failure_cause: cause });
const repeatOf = (original) => ({
  run: {
    ...DONE,
    run_id: "run-second",
    status: "rejected",
    passed: false,
    failure_cause: "file_problem",
    issues: [{ code: "duplicate_file", message: "File content already landed." }],
  },
  existing_run: original,
});

const CAUSES = ["busy", "interrupted", "server_fault", "conflict"];
const SAVED_TEXT = /saved/i;
const NOT_IN_REPORTS = /not (yet )?(in|reached) (your |the )?reports/i;
const UNKNOWN_TEXT = /don't know|may or may not|can't reach|couldn't reach|lost the connection/i;

const ROUTES = [
  "account-transactions",
  "subscriptions",
  "contract-prices",
  "budgets",
  "loan-repayments",
];

const navigation = {
  redirect: (to) => {
    throw new Error(`redirect ${to}`);
  },
  useRouter: () => ({ refresh() {} }),
};
const Link = ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children);
const PAGE_STUBS = {
  "next/link": Link,
  "next/navigation": navigation,
  "@/components/app-shell": {
    AppShell: ({ children }) => React.createElement("main", null, children),
  },
  "@/components/upload-detection-wizard": { UploadDetectionWizard: () => null },
};

// Stands for backendRequest in both of its call forms.
function backend({ upload, lookup }) {
  const calls = [];
  const backendRequest = async (first, second, third) => {
    const typed = typeof second === "string";
    const method = typed ? first : second?.method || "GET";
    const target = typed ? second : first;
    const options = (typed ? third : second) || {};
    calls.push({ method: method.toUpperCase(), target });
    if (method.toUpperCase() === "POST") return upload();
    const url = new URL(target, "http://api.test");
    const sha = url.searchParams.get("sha256") || options.params?.query?.sha256;
    if (url.pathname === "/runs" && sha) {
      return lookup ? lookup(sha) : json({ runs: [] });
    }
    throw new TypeError("fetch failed");
  };
  return { backendRequest, calls };
}

const down = () => {
  throw new TypeError("fetch failed");
};

async function post(route, api, { json: wantsJson = false } = {}) {
  const { POST } = load(`app/upload/${route}/route.js`, {
    "@/lib/backend": { backendRequest: api.backendRequest },
  });
  const body = new FormData();
  body.set("file", new File([BYTES], "bank.csv", { type: "text/csv" }));
  body.set("source_name", "t");
  return POST(
    new Request(`http://web.test/upload/${route}`, {
      method: "POST",
      headers: { accept: wantsJson ? "application/json" : "text/html", cookie: "s=1" },
      body,
    }),
  );
}

async function renderUploadPage(searchParams, { apiDown = false } = {}) {
  const answer = (value) => async () => (apiDown ? down() : value);
  const page = load("app/upload/page.js", {
    ...PAGE_STUBS,
    "@/lib/backend": {
      getCurrentUser: answer({ role: "admin" }),
      getSourceAssets: answer([]),
      getKnownAccounts: answer([]),
      getRun: answer(DONE),
    },
  }).default;
  return text(renderToStaticMarkup(await page({ searchParams })));
}

// What the person reads after a plain form post, with the API still gone.
async function shownAfter(response) {
  const location = response.headers.get("location");
  if (!location) {
    assert.match(response.headers.get("content-type") || "", /text\/html/);
    return text(await response.text());
  }
  const url = new URL(location, "http://web.test");
  assert.equal(url.pathname, "/upload", `redirects to ${location}`);
  return renderUploadPage(Object.fromEntries(url.searchParams), { apiDown: true });
}

async function renderRunPage(run) {
  const page = load("app/runs/[runId]/page.js", {
    ...PAGE_STUBS,
    "@/lib/backend": {
      getCurrentUser: async () => ({ role: "admin" }),
      getRun: async () => ({
        ...run,
        header: ["a", "b"],
        context: null,
        recovery: { retry_supported: true, retry_kind: "account_transactions" },
      }),
      getSourceLineage: async () => [],
      getPublicationAudit: async () => [],
      getTransformationAudit: async () => [],
    },
  }).default;
  return text(
    renderToStaticMarkup(await page({ params: { runId: run.run_id }, searchParams: {} })),
  );
}

const outcomeOf = (status, payload) =>
  load("lib/upload-route.js", { "@/lib/backend": {} }).buildUploadOutcome(
    { ok: status < 300, status },
    payload,
    "account-upload-failed",
  );

// ------------------------------------------------------------ JSON outcomes

for (const cause of CAUSES) {
  for (const status of [201, 500, 503]) {
    test(`a saved run is "saved", never failed (${cause}, ${status})`, () => {
      const result = outcomeOf(status, { run: saved(cause) });
      assert.equal(result.outcome, "saved");
      assert.equal(result.run.run_id, "run-first");
      assert.match(result.message, SAVED_TEXT);
      assert.match(result.message, NOT_IN_REPORTS);
      assert.doesNotMatch(result.message, /fail|reject/i);
    });
  }
}

test("a server fault says it is not the file, unlike busy or interrupted", () => {
  const fault = outcomeOf(500, { run: saved("server_fault") }).message;
  assert.match(fault, /(app|server)/i);
  for (const cause of ["busy", "interrupted", "conflict"]) {
    assert.notEqual(outcomeOf(201, { run: saved(cause) }).message, fault);
  }
});

test("done is said only for a run that is in the reports", () => {
  const done = outcomeOf(201, { run: DONE, promotion: { skipped: false } });
  assert.equal(done.outcome, "landed");
  const waiting = outcomeOf(201, { run: saved("busy"), promotion: { skipped: false } });
  assert.equal(waiting.outcome, "saved");
});

test("a repeat of an imported file is already imported and shows the first run", () => {
  const result = outcomeOf(409, repeatOf(DONE));
  assert.equal(result.outcome, "duplicate");
  assert.equal(result.run.run_id, "run-first");
});

test("a repeat of a saved file says saved, not already imported", () => {
  const result = outcomeOf(409, repeatOf(saved("server_fault")));
  assert.equal(result.outcome, "saved");
  assert.equal(result.run.run_id, "run-first");
});

test("the in-page upload keeps the saved outcome", () => {
  const { normalizeUploadOutcome } = load("lib/source-upload.js");
  const result = normalizeUploadOutcome(outcomeOf(500, { run: saved("server_fault") }));
  assert.equal(result.outcome, "saved");
  assert.match(result.message, SAVED_TEXT);
});

test("an already imported file is not shown in red on /sources", () => {
  const outcome = { ...outcomeOf(409, repeatOf(DONE)) };
  const state = { phase: "idle", outcome, isOpen: false };
  const controller = { subscribe: () => () => {}, getState: () => state };
  const { SourceRowUpload } = load("components/source-row-upload.js", {
    "next/link": Link,
    "next/navigation": navigation,
    "@/components/dry-run-preview": { DryRunPreview: () => null },
    "@/lib/source-upload": {
      describeRowUpdate: () => null,
      sourceUploadController: () => controller,
    },
  });
  const html = renderToStaticMarkup(
    React.createElement(SourceRowUpload, { sourceAssetId: "a", sourceLabel: "A", renderId: "1" }),
  );
  assert.ok(text(html).includes(outcome.message));
  assert.doesNotMatch(html, /errorBanner/);
});

// ------------------------------------------------------------- plain forms

for (const route of ROUTES) {
  for (const status of [201, 500]) {
    test(`${route}: a saved upload goes to its run, not to an error (${status})`, async () => {
      const api = backend({ upload: () => json({ run: saved("server_fault") }, status) });
      const response = await post(route, api);
      assert.equal(response.status, 303);
      assert.equal(response.headers.get("location").split("?")[0], "/runs/run-first");
    });
  }

  test(`${route}: a repeat goes to the first import, not to an error`, async () => {
    const api = backend({ upload: () => json(repeatOf(DONE), 409) });
    const response = await post(route, api);
    assert.equal(response.status, 303);
    assert.match(response.headers.get("location"), /^\/(runs|ingest-summary)\/run-first\b/);
    assert.doesNotMatch(response.headers.get("location"), /error=/);
  });
}

// --------------------------------------------------------- API unreachable

for (const route of [...ROUTES, "ha-states"]) {
  test(`${route}: with the API down the web app shows its own message`, async () => {
    const api = backend({ upload: down, lookup: down });
    const { POST } = load(`app/upload/${route}/route.js`, {
      "@/lib/backend": { backendRequest: api.backendRequest },
    });
    const body = new FormData();
    const content = route === "ha-states" ? "[]" : BYTES;
    body.set("file", new File([content], "bank.csv"));
    const response = await POST(
      new Request(`http://web.test/upload/${route}`, { method: "POST", body }),
    );
    assert.match(await shownAfter(response), UNKNOWN_TEXT);
  });
}

// A connection lost during the upload: the file is looked up before anything
// is said about it.
for (const route of ROUTES) {
  test(`${route}: lost connection, lookup finds the file saved`, async () => {
    let asked;
    const api = backend({
      upload: down,
      lookup: (sha) => {
        asked = sha;
        return json({ runs: [saved("interrupted")] });
      },
    });
    const response = await post(route, api);
    assert.equal(asked, SHA);
    assert.equal(response.status, 303);
    assert.equal(response.headers.get("location").split("?")[0], "/runs/run-first");
  });
}

for (const [name, runs, outcome] of [
  ["in the reports", [DONE], /^(landed|duplicate)$/],
  ["saved", [saved("interrupted")], /^saved$/],
  ["not found", [], /^unconfirmed$/],
]) {
  test(`in-page upload, lost connection, file ${name}`, async () => {
    const api = backend({ upload: down, lookup: () => json({ runs }) });
    const response = await post("account-transactions", api, { json: true });
    const result = await response.json();
    assert.match(result.outcome, outcome);
    if (runs.length) assert.equal(result.run.run_id, "run-first");
    else assert.match(result.message, UNKNOWN_TEXT);
  });
}

test("a bare 500 is looked up before anything is said", async () => {
  const api = backend({
    upload: () => new Response("Internal Server Error", { status: 500 }),
    lookup: () => json({ runs: [saved("server_fault")] }),
  });
  const response = await post("account-transactions", api, { json: true });
  assert.equal((await response.json()).outcome, "saved");
});

// ------------------------------------------------------------- after reload

const CAUSE_TEXT = {
  busy: /busy|interrupted/i,
  interrupted: /interrupted/i,
  server_fault: /(wrong|fault|problem) (in|with|on) the (app|server)|not (in|with) your file/i,
  conflict: /conflict|already (stored|in|held|there)/i,
};

for (const cause of CAUSES) {
  test(`the run page shows saved and the cause after a reload (${cause})`, async () => {
    const page = await renderRunPage(saved(cause));
    assert.match(page, SAVED_TEXT);
    assert.match(page, NOT_IN_REPORTS);
    assert.match(page, CAUSE_TEXT[cause]);
    assert.doesNotMatch(page, /upload failed/i);
  });
}

test("the run page of a rejected file says it was not imported", async () => {
  const page = await renderRunPage({
    ...DONE,
    status: "rejected",
    passed: false,
    failure_cause: "file_problem",
    issues: [{ code: "type_mismatch", message: "bad amount" }],
  });
  assert.match(page, /not imported|nothing was imported/i);
});
