"use strict";
// Display rules that were broken once: month labels evenly apart, and retro
// tables that say what each value is at phone width.

const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const { build } = require("esbuild");

const FRONTEND = path.resolve(__dirname, "..");

async function load(name) {
  const out = await build({
    entryPoints: [path.join(FRONTEND, "components", name)],
    bundle: true, write: false, platform: "node", format: "cjs", external: ["react"], loader: { ".js": "jsx" }
  });
  const module = { exports: {} };
  new Function("module", "exports", "require", out.outputFiles[0].text)(module, module.exports, require);
  return module.exports;
}

test("the labels under a chart are evenly apart and always name the last month", async () => {
  const { axisLabels } = await load("sparkline-chart.js");
  for (let n = 1; n <= 40; n += 1) {
    const shown = axisLabels(Array.from({ length: n }, (_, at) => `m${at}`));
    const at = shown.map((tick) => tick.index);
    assert.equal(at.at(-1), n - 1);
    assert.ok(at.length <= 6, `${n} points: ${at}`);
    assert.ok(n > 6 || at.length === n, `${n} points: ${at}`);
    for (const some of [at, shown.filter((tick) => tick.rank === 1).map((tick) => tick.index)]) {
      assert.ok(new Set(some.slice(1).map((index, j) => index - some[j])).size <= 1, `${n} points: ${some}`);
      assert.ok(n < 2 || some.length > 1, `${n} points: ${some}`);
    }
  }
});

test("a retro table names every value but the row's title", async () => {
  const { RetroTable } = await load("retro-table.js");
  const h = React.createElement;
  const html = renderToStaticMarkup(
    h(RetroTable, { label: "Ratios" },
      h("thead", null, h("tr", null, h("th", null, "Ratio"), h("th", null, "Period"), false, h("th", null, "Share"))),
      h("tbody", null,
        [h("tr", { key: "a" }, h("td", null, "Housing"), h("td", null, "2026-12"), false, h("td", null, "0.0", "%"))],
        h("tr", null, h("td", null, "Debt"), h("td", { colSpan: 2 }, "Not known")))));
  assert.match(html, /role="region" aria-label="Ratios" tabindex="0"/);
  assert.match(html, /<td data-primary="true"><span class="rtableValue">Housing<\/span><\/td><td data-label="Period"><span class="rtableValue"><span class="figure">2026-12<\/span><\/span><\/td><td data-label="Share"><span class="rtableValue">0.0%<\/span>/);
  const none = renderToStaticMarkup(h(RetroTable, { label: "None" }, h("thead", null, h("tr", null, h("th", null, "A"))), h("tbody", null, [])));
  const time = renderToStaticMarkup(h(RetroTable, { label: "Time" }, h("thead", null, h("tr", null, h("th", null, "A"))), h("tbody", null, h("tr", null, h("td", null, "2026-12-26T11:39:12+00:00")))));
  assert.match(time, /<span class="figure">2026-12-26<\/span><wbr\/><span class="figure">T11:39:12\+00:00<\/span>/);
  assert.equal(none, '<div class="retroEmptyState">Nothing here yet (A).</div>');
  assert.match(html, /<td colSpan="2"><span class="rtableValue">Not known/i);
});

test("retro's buttons to the classic pages use the address that page has", () => {
  const fs = require("node:fs");
  for (const page of ["money", "operations", "utilities"]) {
    const text = fs.readFileSync(path.join(FRONTEND, "app/retro", page, "page.js"), "utf8");
    assert.match(text, /className="retroActionLink" href=\{descriptor\.href\}/);
    assert.doesNotMatch(text, /nav_path/);
  }
});
