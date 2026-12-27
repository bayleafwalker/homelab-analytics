"use strict";
// Tables must read at phone width: every one goes through <ResponsiveTable> or
// <RetroTable>, apart from matrices kept inside a focusable scroll region. A
// retro cell splits a date from its time only when the whole value is one.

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

const COMPONENTS = ["components/responsive-table.js", "components/retro-table.js"];
// Two-way grids: a row is not a record, so it cannot become a slip.
const MATRICES = [
  "components/almanac/calendar.js",
  "components/almanac/months.js",
  "components/heat-grid.js",
];

const sources = (dir) =>
  fs.readdirSync(path.join(FRONTEND, dir), { withFileTypes: true }).flatMap((entry) => {
    const rel = `${dir}/${entry.name}`;
    if (entry.isDirectory()) return sources(rel);
    return /\.(js|jsx|ts|tsx)$/.test(entry.name) ? [rel] : [];
  });

const read = (rel) => fs.readFileSync(path.join(FRONTEND, rel), "utf8");
const code = (rel) => read(rel).replace(/^\s*\/\/.*$/gm, "");

test("no table is written by hand outside the table components and the matrices", () => {
  const raw = [...sources("app"), ...sources("components")].filter((rel) => /<table\b/.test(code(rel)));
  assert.deepEqual(raw.sort(), [...COMPONENTS, ...MATRICES].sort());
});

test("each matrix holds one table, inside a focusable labelled scroll region", () => {
  for (const rel of MATRICES) {
    assert.equal(code(rel).match(/<table\b/g).length, 1, rel);
    assert.match(code(rel), /<div[^>]*tableRegion[^>]*role="region" aria-label=\{[^\n]*tabIndex=\{0\}/, rel);
  }
});

function retroTable() {
  const { code: js } = esbuild.transformSync(read("components/retro-table.js"), {
    loader: "jsx",
    format: "cjs",
    jsx: "automatic",
  });
  const mod = new Module("retro-table", module);
  mod.paths = Module._nodeModulePaths(path.join(FRONTEND, "components"));
  mod._compile(js, path.join(FRONTEND, "components/retro-table.js"));
  return mod.exports.RetroTable;
}

const h = React.createElement;
const RetroTable = retroTable();

function cell(value) {
  const html = renderToStaticMarkup(
    h(RetroTable, { label: "Events" },
      h("thead", null, h("tr", null, h("th", null, "Name"), h("th", null, "When"))),
      h("tbody", null, h("tr", null, h("td", null, "Row"), h("td", null, value))),
    ),
  );
  return html.match(/<td data-label="When"><span class="rtableValue">(.*?)<\/span><\/td>/)[1];
}

test("a date, with or without a time, keeps each part in one piece", () => {
  for (const date of ["2026-12", "2026-12-01"]) {
    assert.equal(cell(date), `<span class="figure">${date}</span>`);
  }
  for (const time of [
    "T10:30",
    "T10:30:05Z",
    " 10:30:05",
    "T10:30:05.123456+00:00",
    " 10:30 UTC",
    "T10:30:05-0500",
  ]) {
    assert.equal(
      cell(`2026-12-01${time}`),
      `<span class="figure">2026-12-01</span><wbr/><span class="figure">${time}</span>`,
    );
  }
});

test("text that only begins with a date is left whole", () => {
  for (const value of [
    "2026-12-01 statement from Example Bank",
    "2026-12-01T10:00 and later",
    "2026-12-01-export.csv",
    "2026-12 to 2027-01",
    "2026-1234",
  ]) {
    assert.equal(cell(value), value);
  }
});

function responsiveTable() {
  const { code: js } = esbuild.transformSync(read("components/responsive-table.js"), {
    loader: "jsx",
    format: "cjs",
    jsx: "automatic",
  });
  const mod = new Module("responsive-table", module);
  mod.paths = Module._nodeModulePaths(path.join(FRONTEND, "components"));
  mod._compile(js, path.join(FRONTEND, "components/responsive-table.js"));
  return mod.exports.ResponsiveTable;
}

const ResponsiveTable = responsiveTable();
const table = (count, props) =>
  renderToStaticMarkup(
    h(ResponsiveTable, {
      label: "Schedule",
      rows: Array.from({ length: count }, (_, id) => ({ id, when: "2026-12-01", key: "a_long_identifier" })),
      rowKey: "id",
      columns: [{ key: "when", header: "When" }, { key: "key", header: "Key" }],
      ...props,
    }),
  );

test("a long foldable schedule starts closed and states its row count", () => {
  assert.match(table(25, { foldable: true }), /^<details><summary[^>]*>25 rows<\/summary>/);
  assert.doesNotMatch(table(24, { foldable: true }), /<details/);
  assert.doesNotMatch(table(25), /<details/);
});

test("a date cell is marked so it is not broken like a long identifier", () => {
  const html = table(1);
  assert.match(html, /<td data-label="When" data-align="start" data-date="true">/);
  assert.match(html, /<td data-label="Key" data-align="start">/);
});
