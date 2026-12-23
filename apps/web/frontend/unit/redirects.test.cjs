"use strict";
// Route handlers must redirect with an app path: the standalone server builds
// request.url from its bind address, so an absolute URL derived from it sends
// the browser to https://0.0.0.0:8081.

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const Module = require("node:module");

const FRONTEND = path.resolve(__dirname, "..");
const req = Module.createRequire(path.join(FRONTEND, "package.json"));
const esbuild = req("esbuild");

function compile(rel, stubs) {
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "js",
    format: "cjs",
    sourcefile: filename,
  });
  const mod = new Module(filename, module);
  mod.filename = filename;
  mod.paths = Module._nodeModulePaths(path.dirname(filename));
  const origLoad = Module._load;
  Module._load = function (request, parent, isMain) {
    if (parent === mod && stubs[request]) return stubs[request];
    return origLoad.call(this, request, parent, isMain);
  };
  try {
    mod._compile(code, filename);
  } finally {
    Module._load = origLoad;
  }
  return mod.exports;
}

const next = { NextResponse: req("next/server").NextResponse };
const redirect = compile("lib/redirect.js", { "next/server": next });

function loginRoute(status, headers = {}) {
  return compile("app/auth/login/route.js", {
    "next/server": next,
    "@/lib/redirect": redirect,
    "@/lib/backend": {
      backendRequest: async () => new Response(null, { status, headers }),
      copyBackendSetCookies: () => {},
    },
  });
}

// What the container's server hands the handler, whatever the browser asked for.
const BOUND = "https://0.0.0.0:8081/auth/login";
const form = () =>
  new Request(BOUND, { method: "POST", body: new URLSearchParams({ username: "u", password: "p" }) });

test("a failed and a successful login redirect to app paths", async () => {
  const failed = await loginRoute(401).POST(form());
  assert.equal(failed.status, 303);
  assert.equal(failed.headers.get("location"), "/login?error=invalid-credentials");
  const ok = await loginRoute(200).POST(form());
  assert.equal(ok.headers.get("location"), "/");
});

test("an identity provider URL from the backend is passed through", async () => {
  const idp = "https://auth.example.test/application/o/authorize/?client_id=x";
  const route = loginRoute(302, { location: idp });
  const response = await route.GET({
    url: BOUND,
    nextUrl: new URL(BOUND),
    headers: new Headers(),
  });
  assert.equal(response.status, 302);
  assert.equal(response.headers.get("location"), idp);
});

test("no route handler or helper builds a redirect from the request URL", () => {
  const offenders = [];
  for (const root of ["app", "lib"]) {
    for (const name of fs.readdirSync(path.join(FRONTEND, root), { recursive: true })) {
      if (!/\.(js|ts)$/.test(name)) continue;
      const source = fs.readFileSync(path.join(FRONTEND, root, name), "utf8");
      if (/NextResponse\.redirect\(|,\s*request\.url\s*\)/.test(source)) offenders.push(`${root}/${name}`);
    }
  }
  assert.deepEqual(offenders, []);
});

test("characters a header cannot carry are encoded, existing escapes are kept", () => {
  const location = redirect.redirectTo("/runs/\u20ac x?a=%2F\nb").headers.get("location");
  assert.equal(location, "/runs/%E2%82%AC%20x?a=%2F%0Ab");
});
