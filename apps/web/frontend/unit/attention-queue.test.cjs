"use strict";

// Attention consumers: labels follow 3 = high, order is kept as received,
// repeated IDs stay visible, and items link to their own record page.

const assert = require("node:assert/strict");
const Module = require("node:module");
const path = require("node:path");
const test = require("node:test");
const { build } = require("esbuild");
const { renderToStaticMarkup } = require("react-dom/server");

const root = path.resolve(__dirname, "..");

// Server pages run for real against the API answers in `replies`; only
// Next.js request plumbing, the shell and server-only panels are replaced.
const STUBS = {
  "next/headers": "export const cookies = () => ({ toString: () => '' });",
  "next/navigation": `
    const stop = (digest) => { throw Object.assign(new Error(digest), { digest }); };
    export const redirect = (to) => stop("NEXT_REDIRECT;" + to);
    export const notFound = () => stop("NEXT_NOT_FOUND");`,
  "@/components/app-shell": "export const AppShell = ({ title, children }) => <main><h1>{title}</h1>{children}</main>;",
  "@/components/explain-server": "export const Explain = () => null;",
  "@/components/retro-shell": "export const RetroShell = ({ children }) => <main>{children}</main>;",
};


async function load(relative) {
  const entry = path.join(root, relative);
  const result = await build({
    entryPoints: [entry],
    bundle: true,
    format: "cjs",
    loader: { ".js": "jsx" },
    jsx: "automatic",
    platform: "node",
    write: false,
    external: ["react", "react-dom", "react/jsx-runtime", "next/link"],
    plugins: [{
      name: "page-harness",
      setup(b) {
        b.onResolve({ filter: /.*/ }, ({ path: request }) => (
          request in STUBS ? { path: request, namespace: "stub" } : undefined
        ));
        b.onLoad({ filter: /.*/, namespace: "stub" }, ({ path: request }) => (
          { contents: STUBS[request], loader: "jsx", resolveDir: root }
        ));
        b.onResolve({ filter: /^@\// }, ({ path: request }) => (
          b.resolve(`./${request.slice(2)}`, { resolveDir: root, kind: "import-statement" })
        ));
      },
    }],
  });
  const loaded = new Module(entry, module);
  loaded.filename = entry;
  loaded.paths = Module._nodeModulePaths(path.dirname(entry));
  loaded._compile(result.outputFiles[0].text, entry);
  return loaded.exports;
}

process.env.HOMELAB_ANALYTICS_API_BASE_URL = "http://api.test";

function serve(t, replies) {
  const requests = [];
  t.mock.method(globalThis, "fetch", async (input) => {
    const url = new URL(input.url ?? input);
    requests.push(url.pathname + url.search);
    const reply = replies[url.pathname] ?? { body: { rows: [], datasets: [], runs: [], files: [], waiting: [] } };
    if (reply instanceof Error) throw reply;
    return new Response(JSON.stringify(reply.body ?? {}), {
      status: reply.status ?? 200,
      headers: { "content-type": "application/json" },
    });
  });
  return requests;
}

const user = { body: { user: { username: "synthetic", role: "reader" } } };
const item = (severity, title, extra = {}) => ({
  item_id: `anomaly_${title}`, item_type: "anomaly", title, detail: "", severity, source_domain: "finance", ...extra,
});
// The API's order. U+1F600 follows U+FF21 by code point but precedes it by
// UTF-16 unit, so any re-sort in JavaScript shows here.
const FEED = [
  item(3, "High", { item_id: "review_grid/north_expiring", item_type: "contract_review", source_domain: "utilities" }),
  item(2, "\uFF21"),
  item(2, "\u{1F600}"),
  item(1, "Low"),
  item(1, "Low"),
  item(99, "Odd"),
];
const LABELS = ["urgent", "soon", "soon", "watch", "watch", "priority unknown"];

const text = (html) => html.replace(/<[^>]+>/g, "|");
const pills = (html) => [...html.matchAll(/class="pill"[^>]*>([^<]+)</g)].map((m) => m[1]);
const links = (html) => [...html.matchAll(/href="(\/review\/[^"]+)"/g)].map((m) => m[1].replaceAll("&amp;", "&"));
function assertOrder(html, titles) {
  let at = -1;
  for (const title of titles) {
    at = text(html).indexOf(`|${title}|`, at + 1);
    assert.notEqual(at, -1, `${title} missing or out of order`);
  }
}

test("priority labels follow the published contract", async () => {
  const { attentionPriority } = await load("lib/attention.js");
  assert.deepEqual([3, 2, 1].map((s) => attentionPriority(s).tone), ["warn", "warm", "neutral"]);
  for (const unknown of [0, 4, 99, -1, 2.5, null, undefined, NaN, "x"]) {
    assert.equal(attentionPriority(unknown).label, "priority unknown", String(unknown));
    assert.equal(attentionPriority(unknown).tone, "neutral", String(unknown));
  }
});

test("record links carry the whole ID and exist only for known kinds", async () => {
  const { attentionHref } = await load("lib/attention.js");
  const id = "review_a/b?c&d=e%2F \u{1F600}_reason";
  const url = new URL(attentionHref({ item_type: "contract_review", item_id: id }), "http://web.test");
  assert.equal(url.pathname, "/review/contract_review");
  assert.equal(url.searchParams.get("id"), id);
  assert.equal(attentionHref({ item_type: "constructor", item_id: "a" }), null);
  assert.equal(attentionHref({ item_type: "anomaly" }), null);
});

for (const [name, file, props, labelled] of [
  ["dashboard", "app/overview/page.js", { searchParams: {} }, FEED.length],
  ["first answer", "app/first-answer/page.js", {}, 6],
  ["ingest summary", "app/ingest-summary/[runId]/page.js", { params: { runId: "r1" }, searchParams: {} }, 5],
  ["review", "app/review/page.js", { searchParams: {} }, FEED.length],
  ["operating picture", "app/operating-picture/page.js", {}, FEED.length],
]) {
  test(`${name} keeps the API order, labels and links`, async (t) => {
    serve(t, {
      "/auth/me": user,
      "/reports/attention-items": { body: { rows: FEED } },
      "/runs/r1": { body: { run: { run_id: "r1", status: "landed", dataset_name: "d", issues: [] } } },
    });
    const { default: Page } = await load(file);
    const html = renderToStaticMarkup(await Page(props));
    const shown = FEED.slice(0, labelled);
    assertOrder(html, shown.map((row) => row.title));
    assert.deepEqual(pills(html).filter((label) => LABELS.includes(label)), LABELS.slice(0, labelled));
    assert.deepEqual(
      links(html),
      shown.map((row) => `/review/${row.item_type}?${new URLSearchParams({ id: row.item_id })}`)
    );
  });
}

test("the operating picture shows recent changes beside the queue", async (t) => {
  const change = { change_type: "utility_cost", period: "2026-01", description: "Synthetic change", current_value: "2", previous_value: "1", change_pct: "100", direction: "up", currency: "EUR" };
  serve(t, {
    "/auth/me": user,
    "/reports/attention-items": { body: { rows: FEED } },
    "/reports/recent-changes": { body: { rows: [change] } },
  });
  const { default: Page } = await load("app/operating-picture/page.js");
  assert.match(renderToStaticMarkup(await Page()), /class="pill"[^>]*>utility_cost</);
});

test("a past month is labelled but does not link to the current record", async (t) => {
  const month = (booking_month) => ({ booking_month, income: "1", expense: "1", net: "0", currency: "EUR", transaction_count: 1 });
  serve(t, {
    "/auth/me": user,
    "/reports/monthly-cashflow": { body: { rows: [month("2026-01"), month("2026-02")] } },
    "/reports/attention-items": { body: { rows: [item(3, "Old"), item(null, "Unset")], as_of_status: "snapshot" } },
  });
  const { default: Page } = await load("app/overview/page.js");
  const html = renderToStaticMarkup(await Page({ searchParams: { asof: "2026-01" } }));
  assertOrder(html, ["urgent", "Old", "priority unknown", "Unset"]);
  assert.deepEqual(links(html), []);
});

test("the console keeps the API order and marks unknown priorities", async () => {
  const { ConsoleView } = await load("components/console-view.js");
  const React = require("react");
  const html = renderToStaticMarkup(React.createElement(ConsoleView, { attentionItems: FEED }));
  assertOrder(html, FEED.map((row) => row.title));
  assert.deepEqual([...html.matchAll(/data-rank="(S.)"/g)].map((m) => m[1]), ["S1", "S2", "S2", "S3", "S3", "S?"]);
});

test("the wallboard warns for known urgent work only", async () => {
  const { WallboardView } = await load("components/wallboard-view.js");
  const React = require("react");
  const tone = (severity) => /data-tone="(\w+)"><h2[^>]*>Needs a decision/.exec(
    renderToStaticMarkup(React.createElement(WallboardView, { now: new Date(0), attentionItems: [item(severity, "One")] }))
  )[1];
  assert.deepEqual([3, 2, 1, 99].map(tone), ["warn", "warn", "accent", "accent"]);
});

test("the retro shell names the domain and priority", async (t) => {
  serve(t, { "/auth/me": user, "/reports/attention-items": { body: { rows: FEED } } });
  const { default: Page } = await load("app/retro/page.js");
  const html = renderToStaticMarkup(await Page());
  assertOrder(html, ["utilities", "High", "urgent", "finance", "\uFF21", "soon"]);
});

const recordPage = async (kind, id) => {
  const { default: Page } = await load("app/review/[kind]/page.js");
  return renderToStaticMarkup(await Page({ params: { kind }, searchParams: { id } }));
};
const RECORD = "/reports/contract-review-candidates/records/review_grid%2Fnorth_expiring";

test("a record page shows every source row", async (t) => {
  const row = { contract_id: "grid/north", provider: "Grid", utility_type: "electricity", reason: "expiring", score: 3, currency: "EUR", market_reference: null };
  const requests = serve(t, {
    "/auth/me": user,
    [RECORD]: { body: { item_id: "x", rows: [{ ...row, current_price: "0.0849" }, { ...row, current_price: "4.5000" }] } },
  });
  const html = await recordPage("contract_review", "review_grid/north_expiring");
  assert.deepEqual(requests, ["/auth/me", RECORD]);
  for (const fact of ["Grid", "0.0849 EUR", "4.5 EUR", "Unknown"]) assert.ok(text(html).includes(`|${fact}|`), fact);
});

test("a record that cannot be shown says so without transport details", async (t) => {
  const secret = "SYNTHETIC_SECRET http://api.test";
  const states = [
    [{ status: 404, body: { detail: secret } }, /Not in the current report/],
    [{ status: 403, body: { detail: secret } }, /have access to this item/],
    [{ status: 503, body: { detail: secret } }, /shown right now/],
    [{ status: 500, body: { detail: secret } }, /shown right now/],
    [{ body: { rows: null } }, /shown right now/],
    [Object.assign(new TypeError(`fetch failed ${secret}`)), /shown right now/],
  ];
  for (const [reply, message] of states) {
    serve(t, { "/auth/me": user, [RECORD]: reply });
    const html = await recordPage("contract_review", "review_grid/north_expiring");
    t.mock.restoreAll();
    assert.match(html, message);
    assert.match(html, /href="\/review"/);
    assert.doesNotMatch(html, /SYNTHETIC_SECRET|api\.test|fetch failed|\b(403|404|500|503)\b/);
  }
});

test("bad record addresses never reach the API, and a lost session goes to login", async (t) => {
  const requests = serve(t, { "/auth/me": user, [RECORD]: { status: 401 } });
  for (const id of [undefined, "", ".", "..", ["a", "b"]]) {
    assert.match(await recordPage("contract_review", id), /Not in the current report/);
  }
  assert.ok(requests.every((request) => request === "/auth/me"), requests.join());
  await assert.rejects(recordPage("constructor", "a"), { digest: "NEXT_NOT_FOUND" });
  await assert.rejects(recordPage("contract_review", "review_grid/north_expiring"), { digest: "NEXT_REDIRECT;/login" });
});
