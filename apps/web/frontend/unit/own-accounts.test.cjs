"use strict";
// "Is this account yours?": the question, what it says afterwards, and its forms.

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

function load(rel, stubs = {}) {
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "jsx",
    format: "cjs",
    jsx: "automatic",
    sourcefile: filename
  });
  const mod = new Module(filename, module);
  mod.filename = filename;
  mod.paths = Module._nodeModulePaths(path.join(FRONTEND, "app"));
  const origLoad = Module._load;
  Module._load = function (request, parent, isMain) {
    if (parent === mod && stubs[request]) return stubs[request];
    if (parent === mod && request.startsWith("react")) return req(request);
    return origLoad.call(this, request, parent, isMain);
  };
  try {
    mod._compile(code, filename);
  } finally {
    Module._load = origLoad;
  }
  return mod.exports;
}

const Link = ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children);
const view = load("components/own-accounts.js", {
  "next/link": { __esModule: true, default: Link },
  "@/lib/format": { formatMoney: (value, currency) => `${value} ${currency}`, formatDay: String }
});
const render = (Component, props) => renderToStaticMarkup(React.createElement(Component, props));

const card = { account_id: "Card", count: 3, totals: [{ currency: "EUR", amount: "1234.50" }] };
const question = {
  run_id: "r1",
  row_number: 2,
  ends: "7741",
  payee: "Example Card Company",
  accounts: [card]
};
const answer = {
  answer_id: "a1",
  ends: "7741",
  payee: "Example Card Company",
  own: true,
  account_id: "Card",
  taken_back: false,
  left_out_count: 2,
  left_out_totals: [{ currency: "EUR", amount: "160.00" }],
  not_found: [{ booked_at: "2026-12-31", amount: "90.00", currency: "EUR" }],
  changes: [{ seq: 1, action: "answered", actor: "ada", at: "2026-12-24T10:00:00Z", own: true, account_id: "Card" }]
};

test("a question says what matches, and a reader gets no buttons", () => {
  const html = render(view.OwnAccountSection, { questions: [question], answers: [], canAnswer: true });
  assert.match(html, /Is the account ending 7741 yours\?/);
  assert.match(html, /3 payments to Example Card Company \(1234\.50 EUR\) match money in on Card\./);
  assert.match(html, /If it is yours, they count twice until you say so\./);
  assert.match(html, /href="\/review\/own-account\?run=r1&amp;row=2&amp;account=Card"[^>]*>Yes, it is Card</);
  assert.match(html, /action="\/review\/own-account\/answer" method="post"/);
  assert.match(html, /name="account_id" value=""/);
  const reader = render(view.OwnAccountSection, { questions: [question], answers: [], canAnswer: false });
  assert.doesNotMatch(reader, /<form|Yes, it is/);
});

test("two accounts that fit are both offered, none ahead of the other", () => {
  const two = { ...question, accounts: [card, { ...card, account_id: "Joint", count: 1 }] };
  const html = render(view.OwnAccountSection, { questions: [two], answers: [], canAnswer: true });
  assert.match(html, /Yes, it is Card/);
  assert.match(html, /Yes, it is Joint/);
  assert.doesNotMatch(html, /primaryButton/);
});

test("the section and the notice are absent when there is nothing to say", () => {
  assert.equal(render(view.OwnAccountSection, { questions: [], answers: [], canAnswer: true }), "");
  assert.equal(render(view.OwnAccountNotice, { questions: [] }), "");
  assert.match(render(view.OwnAccountNotice, { questions: [question] }), /href="\/review#own-accounts"/);
});

test("after yes it says what changed, what still counts, and how to take it back", () => {
  const html = render(view.OwnAccountResult, { answer, canAnswer: true });
  assert.match(html, /2 payments \(160\.00 EUR\) are not counted as spending/);
  assert.match(html, /1 payment to it still counts as money out/);
  assert.match(html, /action="\/review\/own-account\/a1\/take-back"/);
  const no = { ...answer, own: false, account_id: null, not_found: [] };
  assert.match(render(view.OwnAccountResult, { answer: no, canAnswer: true }), /No figure changes/);
});

test("a payment without its money in is listed, by month if asked", () => {
  const html = render(view.NotFoundPayments, { answers: [answer], month: "2026-12" });
  assert.match(html, /Paid to your Card, not found in its file: 2026-12-31, 90\.00 EUR/);
  assert.equal(render(view.NotFoundPayments, { answers: [answer], month: "2026-11" }), "");
  assert.equal(render(view.NotFoundPayments, { answers: [{ ...answer, taken_back: true }] }), "");
});

test("History shows each change, and offers a change on the newest only", async () => {
  const changes = [
    ...answer.changes,
    { seq: 4, action: "taken_back", actor: "bo", at: "2026-12-26T10:00:00Z", own: null, account_id: null }
  ];
  const page = load("app/runs/changes/page.js", {
    "next/link": { __esModule: true, default: Link },
    "@/components/almanac/shell": { AlmanacShell: ({ children }) => children },
    "@/lib/almanac/texts": load("lib/almanac/texts.js"),
    "@/lib/role": require("../lib/role.js"),
    "@/lib/backend": {
      getCurrentUser: async () => ({ role: "admin" }),
      getImportHistory: async () => ({
        timezone: "UTC",
        entries: [
          { run_id: "r1", seq: 2, action: "imported", at: "2026-12-25T10:00:00Z", file_name: "a.csv" }
        ]
      }),
      getOwnAccounts: async () => ({ answers: [{ ...answer, taken_back: true, changes }] })
    }
  });
  const html = renderToStaticMarkup(await page.default({ searchParams: {} }));
  const order = ["Took back the answer", "a.csv", "Answered: Account ending"].map((t) => html.indexOf(t));
  assert.deepEqual([...order].sort((a, b) => a - b), order);
  assert.equal(html.match(/<form/g).length, 1);
  assert.match(html, /action="\/review\/own-account\/a1\/bring-back"/);
  assert.match(html, /name="back" value="\/runs\/changes"/);
});

test("the forms send what was clicked, and a refusal is said in the app's words", async () => {
  const sent = [];
  let reply = { response: { ok: true, status: 200 }, data: { answer_id: "a1", figures_updated: true } };
  const proxy = load("lib/own-account-change.js", {
    "@/lib/backend": { backendJsonRequest: async (...args) => (sent.push(args), reply) },
    "@/lib/redirect": { redirectTo: (location) => location }
  });
  const post = (fields) =>
    new Request("http://web/x", { method: "POST", body: new URLSearchParams(fields) });
  const fields = { run_id: "r1", row_number: "2", account_id: "Card", request_id: "click" };
  assert.equal(await proxy.answerOwnAccount(post(fields)), "/review?answered=a1");
  assert.deepEqual(sent[0][2].params.path, { run_id: "r1", row_number: 2 });
  assert.deepEqual(sent[0][2].body, { own: true, account_id: "Card", request_id: "click" });
  await proxy.answerOwnAccount(post({ ...fields, account_id: "" }));
  assert.equal(sent[1][2].body.own, false);
  assert.equal(
    await proxy.changeOwnAccountAnswer(post({ back: "https://example.com" }), "a1", "take-back"),
    "/review?own=taken-back"
  );
  reply = { response: { ok: false, status: 409 }, error: { detail: "This was already answered." } };
  assert.equal(await proxy.answerOwnAccount(post(fields)), "/review?own_error=answered");
  assert.equal(
    await proxy.changeOwnAccountAnswer(post({ back: "/runs/changes" }), "a1", "bring-back"),
    "/runs/changes?own_error=answered"
  );
});

test("an answer whose account no file counts for says so and how to choose again", () => {
  const html = render(view.OwnAccountResult, {
    answer: { ...answer, no_file: true },
    canAnswer: true
  });
  assert.match(html, /No file of Card counts now, so nothing is left out/);
  assert.match(html, /take this answer back and choose again/);
});

test("while the figures lag, only that they will follow is said", () => {
  const changed = render(view.OwnAccountChanged, { change: "taken-back", later: true });
  assert.match(changed, /Taken back\. The figures will follow in a moment/);
  assert.doesNotMatch(changed, /as before/);
  assert.match(
    render(view.OwnAccountChanged, { change: "taken-back" }),
    /The figures are as before your answer/
  );
  const answered = render(view.OwnAccountResult, { answer, canAnswer: true, later: true });
  assert.match(answered, /will follow in a moment/);
  assert.doesNotMatch(answered, /left out/);
});

test("a failed preview does not speak of saving", () => {
  assert.match(view.ownAccountError("preview"), /could not be calculated, so nothing was changed/);
});
