// Without sign-in there is no user; every page has to open all the same.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const FRONTEND = path.join(__dirname, "..");

test("without a user a person may do what an operator may", async () => {
  const { roleOf } = await import("../lib/role.js");
  assert.equal(roleOf(undefined), "operator");
  assert.equal(roleOf(null), "operator");
  assert.equal(roleOf({ role: "reader" }), "reader");
});

test("no page reads the role of a user that may be missing", () => {
  const pages = fs
    .readdirSync(path.join(FRONTEND, "app"), { recursive: true })
    .filter((name) => name.endsWith(".js"));
  assert.ok(pages.length > 40);
  const direct = pages.filter((name) => /\buser\.\w/.test(fs.readFileSync(path.join(FRONTEND, "app", name), "utf8")));
  assert.deepEqual(direct, []);
});

test("the frame of the pages does not need a user either", () => {
  for (const name of ["app-shell", "console-shell", "retro-shell"]) {
    const source = fs.readFileSync(path.join(FRONTEND, "components", `${name}.js`), "utf8");
    assert.match(source, /\{user \?[\s(`$]*(<|\{user\.username)/, name);
  }
});
