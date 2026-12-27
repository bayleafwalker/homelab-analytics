"use strict";
// The page about a file that shares bookings with others, and its form.
// The real page, route and lib run; only the API and the app shell are replaced.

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

function load(rel, stubs = {}, cache = new Map()) {
  if (cache.has(rel)) return cache.get(rel).exports;
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "jsx",
    jsx: "automatic",
    format: "cjs",
    sourcefile: filename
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

const row = (key, payee, booked_at = "2026-03-05", file_name = "plain.csv") => ({
  key,
  payee,
  booked_at,
  amount: "-10.00",
  currency: "EUR",
  file_name
});
const OVERLAP = {
  run_id: "r1",
  file_name: "plain.csv",
  state: "waiting",
  imported_as: null,
  already: 3,
  new: 2,
  questions: [
    {
      row: row("p1", "EXAMPLE SHOP 12"),
      candidates: [row("b1", "Example Shop", "2026-03-05", "bank.csv")],
      suggested: "b1"
    }
  ],
  pairs: [
    {
      row: row("p2", "Example Cafe"),
      partner: row("b2", "Example Cafe", "2026-03-08", "bank.csv"),
      why: "near_day"
    }
  ],
  apart: []
};

const stubs = (overlap, role = "operator") => ({
  "next/link": {
    __esModule: true,
    default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children)
  },
  "next/navigation": {
    redirect: (to) => {
      throw new Error(`redirected to ${to}`);
    }
  },
  "@/components/app-shell": {
    AppShell: ({ title, lede, children }) => React.createElement("main", null, title, lede, children)
  },
  "@/lib/backend": {
    getCurrentUser: async () => ({ role }),
    getBlockingRun: async () => null,
    getOverlap: async () => overlap
  }
});
const show = async (overlap, { role, searchParams = {} } = {}) => {
  const page = load("app/runs/[runId]/overlap/page.js", stubs(overlap, role)).default;
  return renderToStaticMarkup(
    await page({ params: Promise.resolve({ runId: "r1" }), searchParams: Promise.resolve(searchParams) })
  );
};
const found = (overlap) => ({ overlap, refusal: null, blockedByRunId: null, blockedReason: null });

test("a waiting file shows the summary and its questions, with nothing chosen", async () => {
  const html = await show(found(OVERLAP));
  assert.match(html, /Nothing of this file is imported yet/);
  assert.match(html, /EXAMPLE SHOP 12/);
  assert.match(html, /name="row\.p1"[^>]*value="b1"/);
  assert.match(html, /name="row\.p1"[^>]*value="new"/);
  assert.doesNotMatch(html, /checked/);
  assert.match(html, /two bookings: count both/);
  assert.match(html, /Leave it: import nothing/);
});

test("answers that were given can be taken back one by one", async () => {
  const html = await show(
    found({
      ...OVERLAP,
      state: "counts",
      questions: [],
      pairs: [{ row: row("p1", "Shop"), partner: row("b1", "The Shop"), why: "answered" }],
      apart: [{ row: row("p3", "Kiosk"), others: [row("b3", "The Kiosk")] }]
    })
  );
  assert.match(html, /The same as 5 Mar 2026, The Shop/);
  assert.match(html, /Not the same as 5 Mar 2026, The Kiosk/);
  assert.match(html, /name="take_back" value="p1"/);
  assert.match(html, /name="take_back" value="p3"/);
});

test("a refusal says why, a reader is sent away, an imported file leads to its import", async () => {
  const html = await show({
    overlap: null,
    refusal: "The stored file can't be read.",
    blockedByRunId: null,
    blockedReason: "unreadable"
  });
  assert.match(html, /can&#x27;t be read/);
  await assert.rejects(show(found(OVERLAP), { role: "reader" }), /redirected to \/runs\/r1$/);
  await assert.rejects(
    show(found({ ...OVERLAP, state: "imported", imported_as: "r2" })),
    /redirected to \/ingest-summary\/r2/
  );
});

test("the suggestions never use one booking twice and keep what was chosen", () => {
  const { withSuggestions, chosenTwice, NEW } = load("lib/overlap-answers.js");
  const questions = ["p1", "p2", "p3"].map((key) => ({ row: { key }, suggested: "b1" }));
  assert.deepEqual(withSuggestions(questions, { p3: "b1" }), { p1: NEW, p2: NEW, p3: "b1" });
  assert.deepEqual([...chosenTwice({ p1: "b1", p2: "b1", p3: NEW, p4: NEW })], ["b1"]);
});

async function send(fields, reply) {
  const sent = [];
  const { POST } = load("app/runs/[runId]/overlap/answer/route.js", {
    "@/lib/backend": {
      backendJsonRequest: async (_method, _path, options) => {
        sent.push(options.body);
        return reply;
      }
    },
    "@/lib/redirect": { redirectTo: (to) => to }
  });
  const to = await POST(
    new Request("http://x/", { method: "POST", body: new URLSearchParams(fields) }),
    { params: Promise.resolve({ runId: "r1" }) }
  );
  return { to, body: sent[0] };
}

test("the form is sent as answers and leads to what happened", async () => {
  const ok = (run_id, state = "counts") => ({
    response: { ok: true, status: 200 },
    data: { run_id, state, figures_updated: true }
  });
  const fields = [
    ["request_id", "q"],
    ["state", "waiting"],
    ["row.p1", "b1"],
    ["row.p2", "new"],
    ["paired", "p2"]
  ];
  const imported = await send(fields, ok("r2"));
  assert.deepEqual(imported.body, {
    answers: [
      { row: "p1", same_as: "b1" },
      { row: "p2", same_as: null }
    ],
    take_back: [],
    request_id: "q"
  });
  assert.equal(imported.to, "/ingest-summary/r2");
  assert.equal((await send(fields, ok("r3", "waiting"))).to, "/runs/r3/overlap?error=again");
  const taken = await send([["take_back", "p1"]], ok("r1"));
  assert.deepEqual([taken.body.take_back, taken.to], [["p1"], "/runs/r1/overlap?done=taken-back"]);
  const refused = await send(fields, {
    response: { ok: false, status: 409 },
    error: { detail: "Answer every question first." }
  });
  assert.equal(refused.to, "/runs/r1/overlap?error=all");
});
