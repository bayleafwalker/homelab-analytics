"use strict";
// Next 15 hands params, searchParams, cookies and headers over as promises, and
// Next 16 takes away the values it still copies onto them. Read without await
// they are then undefined, and nothing fails: a page shows another record or
// none. No figures may be kept between requests either.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const ts = require("typescript");

const FRONTEND = path.resolve(__dirname, "..");
const files = ["app", "lib", "components"].flatMap((dir) =>
  fs.readdirSync(path.join(FRONTEND, dir), { recursive: true })
    .filter((name) => /\.(js|ts)$/.test(name))
    .map((name) => ({ name: `${dir}/${name}`, text: fs.readFileSync(path.join(FRONTEND, dir, name), "utf8") }))
);

const PROMISED = new Set(["params", "searchParams"]);
const isEntry = (name) => /^app\/.*\b(page|layout|route|handlers)\.js$/.test(name) || /-routes\.js$/.test(name);
const isFunction = (node) => ts.isFunctionDeclaration(node) || ts.isFunctionExpression(node) || ts.isArrowFunction(node);

function awaited(node) {
  let up = node.parent;
  while (ts.isParenthesizedExpression(up)) up = up.parent;
  return ts.isAwaitExpression(up);
}

/** The places in a source that read a request's promise as if it were its value. */
function unawaited(text, entry = true) {
  const source = ts.createSourceFile("x.tsx", text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const found = [];
  const report = (node) => found.push(node.getText().slice(0, 60));
  const requestCalls = new Set();
  // The functions Next calls itself: exported, or made by a factory of handlers.
  const exportedAs = new Set([...text.matchAll(/export const \w+ = (\w+);/g)].map(([, name]) => name));
  for (const node of source.statements) {
    if (ts.isExportAssignment(node) && ts.isIdentifier(node.expression)) exportedAs.add(node.expression.text);
    if (ts.isExportDeclaration(node) && node.exportClause) for (const item of node.exportClause.elements) exportedAs.add((item.propertyName || item.name).text);
  }
  const called = (fn) =>
    exportedAs.has(fn.name?.text) ||
    (ts.getCombinedModifierFlags(fn) & ts.ModifierFlags.Export) ||
    (ts.isVariableDeclaration(fn.parent) && ts.getCombinedModifierFlags(fn.parent) & ts.ModifierFlags.Export) ||
    ts.isReturnStatement(fn.parent);

  function checkNames(pattern, scope) {
    for (const element of pattern.elements) {
      if (!PROMISED.has((element.propertyName || element.name).getText())) continue;
      const name = element.name.getText();
      (function uses(node) {
        if (ts.isIdentifier(node) && node.text === name && node.parent !== element) {
          const key = (ts.isPropertyAssignment(node.parent) || ts.isVariableDeclaration(node.parent) || ts.isBindingElement(node.parent)) && node.parent.name === node;
          const member = ts.isPropertyAccessExpression(node.parent) && node.parent.name === node;
          if (!key && !member && !awaited(node)) report(node.parent);
        }
        ts.forEachChild(node, uses);
      })(scope);
    }
  }

  (function visit(node) {
    if (ts.isImportDeclaration(node) && node.moduleSpecifier.text === "next/headers") {
      for (const item of node.importClause.namedBindings.elements) requestCalls.add(item.name.text);
    }
    if (ts.isCallExpression(node) && ts.isIdentifier(node.expression) && requestCalls.has(node.expression.text) && !awaited(node)) report(node);
    if (entry && isFunction(node) && called(node)) {
      for (const parameter of node.parameters) {
        if (ts.isObjectBindingPattern(parameter.name)) checkNames(parameter.name, node.body);
        else (function reads(inner) {
          const whole = ts.isIdentifier(inner) && inner.text === parameter.name.text;
          if (whole && ts.isPropertyAccessExpression(inner.parent) && inner.parent.expression === inner && PROMISED.has(inner.parent.name.text) && !awaited(inner.parent)) report(inner.parent);
          if (whole && ts.isVariableDeclaration(inner.parent) && ts.isObjectBindingPattern(inner.parent.name)) checkNames(inner.parent.name, node.body);
          ts.forEachChild(inner, reads);
        })(node.body);
      }
    }
    ts.forEachChild(node, visit);
  })(source);
  return found;
}

test("the check itself sees each way of reading without waiting", () => {
  const next = 'import { cookies, headers as h } from "next/headers";';
  for (const wrong of [
    "export default function P(props) { return props.params.id }",
    "export default async function P({ params }) { return params.id }",
    "export default async function P({ params, searchParams }) { const q = await searchParams; return params.id }",
    "export async function POST(request, { params }) { return go(params.id) }",
    "export const POST = async (request, { params }) => go(params.id)",
    "export async function POST(request, context) { const { params } = context; return params.id }",
    "export async function GET(request, ctx) { return ctx.params.id }",
    "export async function GET(request, ctx) { return ctx?.params?.path || [] }",
    "async function P(props) { return props.params.id } export default P;",
    "async function POST(request, { params }) { return params.id } export { POST };",
    "async function forward(request, context) { return context.params.path } export const GET = forward;",
    "export async function generateMetadata({ params }) { return { title: params.id } } export default async function P({ params }) { return (await params).id }",
    "export function make() { return async function POST(request, { params }) { return params.id } }",
    `${next} function f() { return cookies().toString() }`,
    `${next} async function f() { return h().get("x") }`
  ]) assert.notDeepEqual(unawaited(wrong), [], wrong);
  for (const right of [
    "export default async function P(props) { const params = await props.params; return params.id }",
    "export default async function P({ params }) { const { id } = await params; return id }",
    "export async function GET(request) { return request.nextUrl.searchParams.get('a') }",
    `${next} async function f() { return (await cookies()).toString() }`
  ]) assert.deepEqual(unawaited(right), [], right);
});

test("pages, handlers and helpers wait for what belongs to the request", () => {
  assert.ok(files.filter((file) => isEntry(file.name)).length > 100);
  assert.deepEqual(files.flatMap((file) => unawaited(file.text, isEntry(file.name)).map((at) => `${file.name}: ${at}`)), []);
});

test("nothing keeps an answer between requests", () => {
  const caching = /force-cache|force-static|unstable_cache|["']use cache["']|\brevalidate\s*[:=]|fetchCache|staleTimes|\.cache\s*=[^=]/;
  assert.deepEqual(files.filter((file) => caching.test(file.text)).map((file) => file.name), []);
  assert.doesNotMatch(fs.readFileSync(path.join(FRONTEND, "next.config.mjs"), "utf8"), caching);
  const client = files.find((file) => file.name === "lib/backend.ts").text;
  assert.equal(client.match(/\bfetch\(/g).length, client.match(/cache: "no-store"/g).length);
});
