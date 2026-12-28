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

// Bundled, so that one component's import of the other resolves.
function component(name) {
  const [{ text }] = esbuild.buildSync({
    entryPoints: [path.join(FRONTEND, "components", name)],
    bundle: true,
    write: false,
    platform: "node",
    format: "cjs",
    external: ["react"],
    loader: { ".js": "jsx" },
  }).outputFiles;
  const mod = new Module(name, module);
  mod.paths = Module._nodeModulePaths(path.join(FRONTEND, "components"));
  mod._compile(text, path.join(FRONTEND, "components", name));
  return mod.exports;
}

const h = React.createElement;
const { RetroTable } = component("retro-table.js");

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

test("text that only begins with a date is not split in two halves", () => {
  assert.equal(
    cell("2026-12-01 statement from Example Bank"),
    '<span class="figure">2026-12-01</span> statement from Example Bank',
  );
  for (const value of ["2026-12 to 2027-01", "2026-1234"]) {
    assert.equal(cell(value), value);
  }
});

const { ResponsiveTable } = component("responsive-table.js");
const table = (count, props, row = {}) =>
  renderToStaticMarkup(
    h(ResponsiveTable, {
      label: "Schedule",
      rows: Array.from({ length: count }, (_, id) => ({ id, ...row })),
      rowKey: "id",
      columns: [{ key: "id", header: "Id" }],
      ...props,
    }),
  );

test("a long foldable schedule shows twelve rows and folds the rest without script", () => {
  const html = table(25, { foldable: true });
  assert.match(html, /^<div class="rtableFold">.*<details><summary><span class="whenClosed">Show all 25 rows<\/span><span class="whenOpen">Show fewer rows<\/span><\/summary><\/details><\/div>$/);
  // Only on a screen: a printed table has every row.
  assert.match(
    read("app/primitives.css"),
    /@media screen \{\s*\.rtableFold:has\(> details:not\(\[open\]\)\) tbody tr:nth-child\(n \+ 13\) \{\s*display: none;\s*\}\s*\}/,
  );
  // Once open, the way back says so and stays on the screen beside the rows.
  assert.match(read("app/primitives.css"), /details\[open\] \{\s*position: sticky;\s*bottom: 0;/);
  assert.match(read("app/primitives.css"), /details\[open\] \.whenClosed,\s*\.rtableFold > details:not\(\[open\]\) \.whenOpen \{\s*display: none;/);
  assert.doesNotMatch(table(24, { foldable: true }), /<details/);
  assert.doesNotMatch(table(25), /<details/);
});

const value = (cellValue) =>
  table(1, { columns: [{ key: "v", header: "V" }] }, { v: cellValue }).match(/<span class="rtableValue">(.*)<\/span><\/td>/)[1];

test("a date or time is never broken, also inside a link", () => {
  const stamp = "2026-12-01T10:30:05.123456+02:00";
  const whole = '<span class="figure">2026-12-01</span><wbr/><span class="figure">T10:30:05.123456+02:00</span>';
  assert.equal(value(stamp), whole);
  assert.equal(value(h("a", { href: "/x" }, stamp)), `<a href="/x">${whole}</a>`);
});

test("a long identifier gets places to break and keeps its text", () => {
  assert.equal(value("mart_loan_schedule_projected"), "mart_<wbr/>loan_<wbr/>schedule_<wbr/>projected");
  assert.equal(value("0123456789abcdef0123456789abcdef"), "01234567<wbr/>89abcdef<wbr/>01234567<wbr/>89abcdef");
  assert.equal(value("transformation"), "transformation");
});

test("a row header column is a th with the row scope", () => {
  const html = table(1, { columns: [{ key: "id", header: "Id", rowHeader: true }] });
  assert.match(html, /<th scope="row"[^>]*><span class="rtableValue">0<\/span><\/th>/);
});

test("each loan has its latest repayment month first and the months to come after them", () => {
  const { varianceByLoan } = component("../lib/loan-variance.js");
  const row = (loan_id, repayment_month) => ({ loan_id, loan_name: `Loan ${loan_id}`, repayment_month });
  const months = ["2026-11", "2026-12", "2027-01", "2027-02"];
  const loans = varianceByLoan([...months.map((m) => row("a", m)), ...months.map((m) => row("b", m))], "2026-12");
  assert.deepEqual(
    loans.map((loan) => [loan.name, loan.rows.map((one) => one.repayment_month)]),
    ["Loan a", "Loan b"].map((name) => [name, ["2026-12", "2026-11", "2027-01", "2027-02"]]),
  );
});

test("no page gives two tables one name", () => {
  for (const page of sources("app").filter((rel) => rel.endsWith("page.js"))) {
    const labels = [...code(page).matchAll(/<ResponsiveTable\s+label="([^"]+)"/g)].map((m) => m[1]);
    const twice = labels.filter((label, n) => labels.indexOf(label) !== n);
    assert.deepEqual(twice, [], page);
  }
});
