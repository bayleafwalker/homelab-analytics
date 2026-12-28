"use strict";
// The page about a file that shares bookings with others, and its form.
// The real page, route and lib run; only the API and the app shell are replaced.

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

function load(rel, stubs = {}, cache = new Map()) {
  if (cache.has(rel)) return cache.get(rel).exports;
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "jsx",
    jsx: "automatic",
    format: "cjs",
    sourcefile: filename
  });
  const mod = new Module(filename, module);
  mod.filename = filename;
  mod.paths = Module._nodeModulePaths(path.dirname(filename));
  cache.set(rel, mod);
  const nodeRequire = Module.createRequire(filename);
  mod.require = (request) => {
    if (Object.hasOwn(stubs, request)) return stubs[request];
    if (request.startsWith("@/")) return load(`${request.slice(2)}.js`, stubs, cache);
    return nodeRequire(request);
  };
  mod._compile(code, filename);
  return mod.exports;
}

const row = (key, payee, booked_at = "2026-03-05", file_name = "plain.csv") => ({
  key,
  payee,
  booked_at,
  amount: "-10.00",
  currency: "EUR",
  file_name
});
const OVERLAP = {
  run_id: "r1",
  file_name: "plain.csv",
  state: "waiting",
  imported_as: null,
  already: 3,
  new: 2,
  questions: [
    {
      row: row("p1", "EXAMPLE SHOP 12"),
      candidates: [row("b1", "Example Shop", "2026-03-05", "bank.csv")],
      suggested: "b1",
      certain: true
    }
  ],
  pairs: [
    {
      row: row("p2", "Example Cafe"),
      partner: row("b2", "Example Cafe", "2026-03-08", "bank.csv"),
      why: "near_day"
    }
  ],
  apart: []
};

const stubs = (overlap, role = "operator") => ({
  "next/link": {
    __esModule: true,
    default: ({ href, children, ...rest }) => React.createElement("a", { href, ...rest }, children)
  },
  "next/navigation": {
    redirect: (to) => {
      throw new Error(`redirected to ${to}`);
    }
  },
  "@/components/app-shell": {
    AppShell: ({ title, lede, children }) => React.createElement("main", null, title, lede, children)
  },
  "@/lib/backend": {
    getCurrentUser: async () => ({ role }),
    getBlockingRun: async () => null,
    getOverlap: async () => overlap
  }
});
const show = async (overlap, { role, searchParams = {} } = {}) => {
  const page = load("app/runs/[runId]/overlap/page.js", stubs(overlap, role)).default;
  return renderToStaticMarkup(
    await page({ params: Promise.resolve({ runId: "r1" }), searchParams: Promise.resolve(searchParams) })
  );
};
const found = (overlap) => ({ overlap, refusal: null, blockedByRunId: null, blockedReason: null });

test("a waiting file shows the summary and its questions, with nothing chosen", async () => {
  const html = await show(found(OVERLAP));
  assert.match(html, /Nothing of this file is imported yet/);
  assert.match(html, /EXAMPLE SHOP 12/);
  assert.match(html, /name="row\.p1"[^>]*value="b1"/);
  assert.match(html, /name="row\.p1"[^>]*value="new"/);
  assert.doesNotMatch(html, /checked/);
  assert.match(html, /two bookings: count both/);
  assert.match(html, /Leave it: import nothing/);
});

test("answers that were given can be taken back one by one", async () => {
  const html = await show(
    found({
      ...OVERLAP,
      state: "counts",
      questions: [],
      pairs: [{ row: row("p1", "Shop"), partner: row("b1", "The Shop"), why: "answered" }],
      apart: [{ row: row("p3", "Kiosk"), others: [row("b3", "The Kiosk")] }]
    })
  );
  assert.match(html, /The same as 5 Mar 2026, The Shop/);
  assert.match(html, /Not the same as 5 Mar 2026, The Kiosk/);
  assert.match(html, /name="take_back" value="p1"/);
  assert.match(html, /name="take_back" value="p3"/);
});

test("a refusal says why, a reader is sent away, an imported file leads to its import", async () => {
  const html = await show({
    overlap: null,
    refusal: "The stored file can't be read.",
    blockedByRunId: null,
    blockedReason: "unreadable"
  });
  assert.match(html, /can&#x27;t be read/);
  await assert.rejects(show(found(OVERLAP), { role: "reader" }), /redirected to \/runs\/r1$/);
  await assert.rejects(
    show(found({ ...OVERLAP, state: "imported", imported_as: "r2" })),
    /redirected to \/ingest-summary\/r2/
  );
});

test("the suggestions never use one booking twice and keep what was chosen", () => {
  const { withSuggestions, chosenTwice, NEW } = load("lib/overlap-answers.js");
  const questions = ["p1", "p2", "p3"].map((key) => ({ row: { key }, suggested: "b1" }));
  assert.deepEqual(withSuggestions(questions, { p3: "b1" }), { p1: NEW, p2: NEW, p3: "b1" });
  assert.deepEqual([...chosenTwice({ p1: "b1", p2: "b1", p3: NEW, p4: NEW })], ["b1"]);
});

async function send(fields, reply) {
  const sent = [];
  const { POST } = load("app/runs/[runId]/overlap/answer/route.js", {
    "@/lib/backend": {
      backendJsonRequest: async (_method, _path, options) => {
        sent.push(options.body);
        return reply;
      }
    },
    "@/lib/redirect": { redirectTo: (to) => to }
  });
  const to = await POST(
    new Request("http://x/", { method: "POST", body: new URLSearchParams(fields) }),
    { params: Promise.resolve({ runId: "r1" }) }
  );
  return { to, body: sent[0] };
}

test("the form is sent as answers and leads to what happened", async () => {
  const ok = (run_id, state = "counts") => ({
    response: { ok: true, status: 200 },
    data: { run_id, state, figures_updated: true }
  });
  const fields = [
    ["request_id", "q"],
    ["state", "waiting"],
    ["row.p1", "b1"],
    ["row.p2", "new"],
    ["paired", "p2"]
  ];
  const imported = await send(fields, ok("r2"));
  assert.deepEqual(imported.body, {
    answers: [
      { row: "p1", same_as: "b1" },
      { row: "p2", same_as: null }
    ],
    leave_out: false,
    take_back: [],
    request_id: "q"
  });
  assert.equal(imported.to, "/ingest-summary/r2");
  assert.equal((await send(fields, ok("r3", "waiting"))).to, "/runs/r3/overlap?error=again");
  const taken = await send([["take_back", "p1"]], ok("r1"));
  assert.deepEqual([taken.body.take_back, taken.to], [["p1"], "/runs/r1/overlap?done=taken-back"]);
  const refused = await send(fields, {
    response: { ok: false, status: 409 },
    error: { detail: "Answer every question first." }
  });
  assert.equal(refused.to, "/runs/r1/overlap?error=all");
});

test("several questions take one answer for the whole file", async () => {
  const more = {
    row: row("p3", "Bus", "2026-03-30"),
    candidates: [row("b3", "Bus", "2026-03-31", "bank.csv")],
    suggested: null,
    certain: true
  };
  const html = await show(found({ ...OVERLAP, questions: [...OVERLAP.questions, more] }));
  assert.match(html, /As in the table: 1 count once, 1 on their own/);
  assert.match(html, /name="likely\.p1" value="b1"/);
  assert.match(html, /name="likely\.p3" value="new"/);
  assert.doesNotMatch(html, /checked/);

  const { readAnswers } = load("lib/overlap-answers.js");
  const answers = (every, extra = []) =>
    readAnswers(new URLSearchParams([["every", every], ["likely.p1", "b1"], ["likely.p3", "new"], ...extra]));
  // A choice left over from deciding one by one does not count beside it.
  assert.deepEqual(answers("likely", [["row.p1", "new"], ["row.p2", "new"]]), [
    { row: "p1", same_as: "b1" },
    { row: "p3", same_as: null },
    { row: "p2", same_as: null }
  ]);
  assert.deepEqual(answers("apart").map((answer) => answer.same_as), [null, null]);
  assert.deepEqual(answers("each", [["row.p1", "b1"]]), [{ row: "p1", same_as: "b1" }]);
});

test("a second tab learns that the file was imported with other answers", async () => {
  const refused = await send([["row.p1", "new"]], {
    response: { ok: false, status: 409 },
    error: { detail: "This file is imported already, with the answers given then. Change them there." }
  });
  assert.equal(refused.to, "/runs/r1/overlap?error=imported");
  await assert.rejects(
    show(found({ ...OVERLAP, state: "imported", imported_as: "r2" }), { searchParams: { error: "imported" } }),
    /redirected to \/runs\/r2\/overlap\?error=imported/
  );
  const html = await show(found({ ...OVERLAP, state: "counts" }), { searchParams: { error: "imported" } });
  assert.match(html, /imported already, perhaps in another tab/);
  assert.match(html, /both bookings of each question count/);
});

test("what an update counts differently is shown with why and the way to correct it", () => {
  const { RecountNotice } = load("components/recount-notice.js", stubs(null));
  const recounts = [
    {
      recount_id: "n1",
      made_at: "2026-12-28T06:00:00+00:00",
      bookings: [
        {
          ...row("x", "Example Shop"),
          account: "Joint",
          times_before: 1,
          times_after: 2,
          files: [{ run_id: "r9", file_name: "march.csv" }]
        }
      ],
      months: [
        {
          month: "2026-03",
          currency: "EUR",
          income_before: "0.00",
          income_after: "0.00",
          expense_before: "13.00",
          expense_after: "23.00"
        }
      ]
    }
  ];
  const html = renderToStaticMarkup(React.createElement(RecountNotice, { recounts, canAnswer: true }));
  assert.match(html, /money out was €13\.00 and is €23\.00/);
  assert.match(html, /once before, twice now/);
  assert.match(html, /Earlier versions counted equal rows of one file once/);
  assert.match(html, /href="\/runs\/r9"/);
  assert.match(html, /upload it again without the extra row/);
  assert.match(html, /action="\/review\/recount\/n1"/);
  const reader = renderToStaticMarkup(React.createElement(RecountNotice, { recounts, canAnswer: false }));
  assert.doesNotMatch(reader, /<form/);
});

const REPEATED = (() => {
  const own = ["p7", "p8"].map((key, n) => row(key, "Cafe", `2026-03-0${n + 3}`));
  const others = ["b7", "b8"].map((key, n) => row(key, "Cafe", `2026-03-0${n + 3}`, "bank.csv"));
  return {
    questions: own.map((one) => ({ row: one, candidates: others, suggested: null, certain: false })),
    group: {
      rows: own,
      others,
      choices: [
        { bookings: 2, answers: [{ row: "p7", same_as: "b7" }, { row: "p8", same_as: "b8" }] },
        { bookings: 3, answers: [{ row: "p7", same_as: "b8" }, { row: "p8", same_as: null }] }
      ],
      months_open: false
    }
  };
})();

test("equal amounts that the files leave open are asked by number, outside the one answer", async () => {
  const sure = { ...OVERLAP.questions[0], row: row("p9", "Bus"), candidates: [row("b9", "Bus")], suggested: "b9" };
  const lone = { ...sure, row: row("p5", "Kiosk"), candidates: [row("b5", "Kiosk")], suggested: null, certain: false };
  const html = await show(
    found({
      ...OVERLAP,
      questions: [...OVERLAP.questions, sure, lone, ...REPEATED.questions],
      repeated: [REPEATED.group]
    })
  );
  const likely = [...html.matchAll(/name="likely\.(\w+)"/g)].map((match) => match[1]);
  assert.deepEqual(likely, ["p1", "p9"]);
  assert.match(html, /How many of these did you actually make\?/);
  assert.match(html, /3 Mar 2026, 4 Mar 2026/);
  assert.match(html, />2: 2 are in both files</);
  assert.match(html, />3: 1 is in both files</);
  const inputs = (name) => html.match(/<input[^>]*>/g).filter((input) => input.includes(`name="${name}"`));
  assert.ok(inputs("row.p5").every((input) => input.includes("required")));
  assert.ok(inputs("row.p7").every((input) => !input.includes("required")));
  assert.doesNotMatch(html, /checked/);
  assert.doesNotMatch(html, /likeliest guess/);
});

test("a number is sent as the answers it stands for", () => {
  const { readAnswers, countValue } = load("lib/overlap-answers.js");
  const [, three] = REPEATED.group.choices;
  const read = (value, ...more) => readAnswers(new URLSearchParams([["count.0", value], ...more]));
  assert.deepEqual(read(countValue(three), ["row.p7", "new"]), three.answers);
  assert.deepEqual(read("each", ["row.p7", "new"]), [{ row: "p7", same_as: null }]);
  assert.deepEqual(read("broken"), []);
});

test("a month that the number leaves open is said", async () => {
  const group = { ...REPEATED.group, months_open: true };
  const html = await show(found({ ...OVERLAP, questions: REPEATED.questions, repeated: [group] }));
  assert.match(html, /Which month each belongs to is then the likeliest guess/);
});

test("a file can be left out without answering", async () => {
  const html = await show(found(OVERLAP));
  assert.match(html, /<button[^>]*formNoValidate=""[^>]*name="leave_out"|<button[^>]*name="leave_out"[^>]*formNoValidate=""/i);
  const left = await send([["leave_out", "1"], ["row.p1", "b1"]], {
    response: { ok: true, status: 200 },
    data: { run_id: "r1", state: "waiting", figures_updated: true }
  });
  assert.deepEqual([left.body.leave_out, left.body.answers, left.to], [true, [], "/upload"]);
});

test("a waiting file is shown on Review and on the front page", () => {
  const waiting = [{ run_id: "r9", file_name: "new.csv", bookings: 41 }];
  const { OpenOverlaps } = load("components/open-overlaps.js", stubs(null));
  const review = (canAnswer) =>
    renderToStaticMarkup(React.createElement(OpenOverlaps, { files: [], waiting, canAnswer }));
  assert.match(review(true), /A file is waiting for you/);
  assert.match(review(true), /new\.csv: its 41 bookings don&#x27;t count\s+yet/);
  assert.match(review(true), /href="\/runs\/r9\/overlap"/);
  assert.doesNotMatch(review(false), /href/);

  const { ToLookAt } = load("components/almanac/to-look-at.js", stubs(null));
  const { TEXTS } = load("lib/almanac/texts.js");
  const front = (language) =>
    renderToStaticMarkup(
      React.createElement(ToLookAt, { t: TEXTS[language], recounts: [], overlaps: { files: [], waiting } })
    );
  assert.match(front("en"), /A file is waiting for you: its 41 bookings don&#x27;t count yet\./);
  assert.match(front("fi"), /Tiedosto odottaa sinua: sen 41 tapahtumaa/);
});

test("a pair that both files' ends leave open is shown and can be corrected", async () => {
  const pair = { row: row("p6", "Lunch"), partner: row("b6", "Lunch", "2026-03-05", "bank.csv"), why: "same_day_near_end" };
  const html = await show(found({ ...OVERLAP, questions: [], pairs: [pair, { ...pair, row: row("p4", "Tram"), why: "same_day" }] }));
  assert.match(html, /name="paired" value="p6"/);
  assert.doesNotMatch(html, /value="p4"/);
});
