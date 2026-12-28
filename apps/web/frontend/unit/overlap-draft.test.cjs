"use strict";
// Choices about a waiting file that were not sent: kept in the browser, per file.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const Module = require("node:module");

const FRONTEND = path.resolve(__dirname, "..");
const esbuild = Module.createRequire(path.join(FRONTEND, "package.json"))("esbuild");

function load(rel) {
  const { code } = esbuild.transformSync(fs.readFileSync(path.join(FRONTEND, rel), "utf8"), { format: "cjs" });
  const mod = new Module(rel, module);
  mod.require = (request) => load(`${request.replace("@/", "")}.js`);
  mod._compile(code, rel);
  return mod.exports;
}
const { forgetDrafts, keepDraft, readDraft } = load("lib/overlap-draft.js");

const question = (key, options, certain = false) => ({
  row: { key },
  candidates: options.map((option) => ({ key: option })),
  suggested: options[0],
  certain
});
const QUESTIONS = [question("p1", ["b1"], true), question("p2", ["b2"], true), question("p3", ["b3", "b4"])];
const NEAR = [{ row: { key: "p5" }, partner: { key: "b5" } }];
const CHOICES = { chosen: { p1: "new", p3: "b4" }, every: "likely", apart: { p5: true } };

function browser() {
  const kept = new Map();
  return {
    get length() {
      return kept.size;
    },
    key: (index) => [...kept.keys()][index] ?? null,
    getItem: (name) => kept.get(name) ?? null,
    setItem: (name, value) => kept.set(name, value),
    removeItem: (name) => kept.delete(name)
  };
}
test.beforeEach(() => {
  Object.defineProperty(globalThis, "localStorage", { value: browser(), configurable: true, writable: true });
});

test("choices come back for their own file only", () => {
  keepDraft("r1", QUESTIONS, CHOICES);
  assert.deepEqual(readDraft("r1", QUESTIONS, NEAR), CHOICES);
  assert.equal(readDraft("r2", QUESTIONS, NEAR), null);
});

test("what the questions no longer offer is left out", () => {
  keepDraft("r1", QUESTIONS, CHOICES);
  const fewer = [QUESTIONS[0], QUESTIONS[1], question("p3", ["b3"])];
  assert.deepEqual(readDraft("r1", fewer, []), { chosen: { p1: "new" }, every: "likely", apart: {} });
});

test("one answer for all is not carried over to another table", () => {
  keepDraft("r1", QUESTIONS, CHOICES);
  const other = [QUESTIONS[0], question("p2", ["b9"], true), QUESTIONS[2]];
  assert.equal(readDraft("r1", other, NEAR).every, null);
});

test("a file that no longer waits is forgotten, other things in the browser stay", () => {
  keepDraft("r1", QUESTIONS, CHOICES);
  keepDraft("r2", QUESTIONS, CHOICES);
  keepDraft("r3", QUESTIONS, CHOICES);
  localStorage.setItem("theme", "retro");
  forgetDrafts(["r2"]);
  assert.equal(readDraft("r1", QUESTIONS, NEAR), null);
  assert.equal(readDraft("r3", QUESTIONS, NEAR), null);
  assert.deepEqual(readDraft("r2", QUESTIONS, NEAR), CHOICES);
  assert.equal(localStorage.getItem("theme"), "retro");
});

test("a browser that keeps nothing, or kept nonsense, changes nothing", () => {
  localStorage.setItem("overlap-draft:r1", "{nonsense");
  assert.equal(readDraft("r1", QUESTIONS, NEAR), null);
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    get() {
      throw new Error("blocked");
    }
  });
  keepDraft("r1", QUESTIONS, CHOICES);
  forgetDrafts([]);
  assert.equal(readDraft("r1", QUESTIONS, NEAR), null);
});
