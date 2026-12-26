"use strict";
// Next 15 hands params, searchParams, cookies and headers over as promises.
// Read without await they are undefined, and nothing fails: a page shows
// another record or none. No figures may be kept between requests either.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const FRONTEND = path.resolve(__dirname, "..");
const files = ["app", "lib", "components"].flatMap((dir) =>
  fs.readdirSync(path.join(FRONTEND, dir), { recursive: true })
    .filter((name) => /\.(js|ts)$/.test(name))
    .map((name) => ({ name: `${dir}/${name}`, text: fs.readFileSync(path.join(FRONTEND, dir, name), "utf8") }))
);

/** The places in a source that read a request's promise as if it were its value. */
function unawaited(text) {
  return [
    ...text.matchAll(/(?<!await )\(?\b(?:props|context)\??\.(?:params|searchParams)\b/g),
    ...text.matchAll(/(?<!await )\b(?:cookies|headers)\(\)/g),
    ...[...text.matchAll(/function \w*\([^)]*\{[^)}]*\b(params|searchParams)\b[^)}]*\}\)/g)].filter(
      ([, name]) => !new RegExp(`await ${name}\\b`).test(text)
    )
  ].map(([found]) => found);
}

test("the check itself sees each old way of reading", () => {
  assert.equal(unawaited("function P({ params }) { params.id }").length, 1);
  assert.equal(unawaited("async function POST(request, { params }) {}").length, 1);
  assert.equal(unawaited("const a = context?.params?.path || []").length, 1);
  assert.equal(unawaited("cookies().toString()").length, 1);
  assert.deepEqual(unawaited("const params = await props.params; (await cookies()).toString()"), []);
});

test("pages and handlers wait for what belongs to the request", () => {
  const entry = /(^app\/.*(page|route|layout|handlers)\.js$)|^lib\//;
  const found = files.filter((file) => entry.test(file.name)).flatMap((file) => unawaited(file.text).map((at) => `${file.name}: ${at}`));
  assert.deepEqual(found, []);
});

test("nothing keeps an answer between requests", () => {
  const caching = /force-cache|force-static|unstable_cache|["']use cache["']|\brevalidate\s*[:=]|fetchCache|staleTimes/;
  assert.deepEqual(files.filter((file) => caching.test(file.text)).map((file) => file.name), []);
  assert.doesNotMatch(fs.readFileSync(path.join(FRONTEND, "next.config.mjs"), "utf8"), caching);
  const client = files.find((file) => file.name === "lib/backend.ts").text;
  assert.equal(client.match(/\bfetch\(/g).length, client.match(/cache: "no-store"/g).length);
});
