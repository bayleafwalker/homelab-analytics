"use strict";
// The battery-plan page must not state more than an assessment does: no saving
// beside an insufficient verdict, no 0% for unknown coverage, and a notice when
// an older result is kept because the source could not be read.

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

let outcome;
const nothing = () => null;
const STUBS = {
  "next/link": { __esModule: true, default: ({ children }) => React.createElement("a", null, children) },
  "@/components/app-shell": {
    AppShell: ({ children }) => React.createElement("main", null, children),
  },
  "@/lib/role": require("../lib/role.js"),
  "@/lib/backend": {
    getBatteryPlanOutcome: async () => outcome,
    getCurrentUser: async () => ({ role: "reader" }),
    getDecisionRecords: async () => [],
    getDecisionReviews: async () => [],
  },
  "../_decisions/decision-ledger": {
    CommitmentTerms: nothing,
    DecisionForm: nothing,
    DecisionHistory: nothing,
    EvidenceTraceForm: nothing,
    decisionErrorCopy: nothing,
    decisionNoticeCopy: nothing,
  },
};

function compile(rel) {
  const filename = path.join(FRONTEND, rel);
  const { code } = esbuild.transformSync(fs.readFileSync(filename, "utf8"), {
    loader: "jsx",
    format: "cjs",
    jsx: "automatic",
    sourcefile: filename,
  });
  const mod = new Module(filename, module);
  mod.filename = filename;
  mod.paths = Module._nodeModulePaths(path.dirname(filename));
  const load = Module._load;
  Module._load = function (request, parent, isMain) {
    return parent === mod && STUBS[request] ? STUBS[request] : load.call(this, request, parent, isMain);
  };
  try {
    mod._compile(code, filename);
  } finally {
    Module._load = load;
  }
  return mod.exports;
}

STUBS["@/components/table-fold"] = compile("components/table-fold.js");
STUBS["@/components/responsive-table"] = compile("components/responsive-table.js");
const Page = compile("app/utilities/battery-plan/page.js").default;

function value(key, role, numeric, extra = {}) {
  return {
    assessment_id: "bpo_1",
    value_key: key,
    value_label: key,
    value_role: role,
    value_status: "estimated",
    value_numeric: numeric,
    value_text: null,
    unit: "EUR",
    is_missing: numeric === null,
    ...extra,
  };
}

function month(overrides = {}) {
  return {
    assessment_id: "bpo_1",
    decision_month: "2026-09",
    assessed_at: "2026-10-01T06:00:00+00:00",
    verdict: "benefit_estimated",
    claim_basis: "source_estimate",
    coverage_pct: "100.0000",
    expected_window_count: 8640,
    complete_window_count: 0,
    missing_window_count: 8640,
    conflicting_window_count: 0,
    freshness_status: "fresh",
    freshness_age_minutes: "5.00",
    freshness_limit_minutes: 15,
    backfill_status: "not_established",
    estimated_savings_eur: "55.0000",
    effective_monthly_cost_eur: "49.0000",
    estimated_net_benefit_eur: "6.0000",
    reason_codes_json: "[]",
    limitations_json: "[]",
    source_run_ids_json: "[]",
    source_entity_ids_json: '{"battery_savings":"sensor.x"}',
    tariff_snapshot_json: null,
    ...overrides,
  };
}

async function render(row, { values = [], sourceChecks = [], assessmentsStopped = null } = {}) {
  outcome = { rows: row ? [row] : [], values, sourceChecks, assessmentsStopped, decision: {}, publicationKeys: [] };
  const html = renderToStaticMarkup(await Page({ searchParams: {} }));
  return html.replace(/<!-- -->|<wbr\/>/g, "").replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

test("a qualified month states its estimate and labels freshness as at assessment", async () => {
  const text = await render(month());
  assert.match(text, /6\.0000 EUR Estimate 55\.0000 EUR minus cost 49\.0000 EUR/);
  assert.match(text, /Coverage 100%/);
  assert.match(text, /Freshness at assessment fresh Assessed 2026-10-01T06:00:00\+00:00/);
  // No HA samples are mapped, so "0 of 8640 windows complete" would mislead.
  assert.doesNotMatch(text, /0 of 8640/);
});

test("an insufficient month shows no figure, even from rows of an earlier release", async () => {
  const text = await render(
    month({
      verdict: "insufficient_evidence",
      claim_basis: "none",
      coverage_pct: "89.7263",
      reason_codes_json: '["monthly_window_counters_incomplete"]',
    }),
    {
      values: [
        value("estimated_savings_eur", "estimate", "55.0000"),
        value("estimated_net_benefit_eur", "estimate", "6.0000"),
        value("effective_monthly_cost_eur", "assumption", "49.0000"),
      ],
    },
  );
  assert.match(text, /No savings claim can be made/);
  assert.match(text, /Estimated net benefit not claimed No saving is stated\. Monthly cost 49\.0000 EUR/);
  assert.doesNotMatch(text, /55\.0000|6\.0000/);
  assert.equal(text.match(/withheld/g).length, 2);
  assert.match(text, /effective_monthly_cost_eur 49\.0000 EUR/);
  assert.match(text, /Coverage 89\.7263%/);
});

test("coverage nobody attested is unknown, not 0%", async () => {
  const reasons = '["monthly_window_counters_missing"]';
  for (const coverage_pct of [null, "0.0000"]) {
    const text = await render(
      month({ verdict: "insufficient_evidence", coverage_pct, reason_codes_json: reasons }),
    );
    assert.match(text, /Coverage unknown/);
    assert.doesNotMatch(text, /(^|\s)0(\.0+)?%/);
  }
  // A real zero is still a zero.
  const zero = await render(month({ verdict: "insufficient_evidence", coverage_pct: "0.0000" }));
  assert.match(zero, /Coverage 0%/);
});

test("kept and waiting months say so", async () => {
  const kept = {
    month: "2026-09",
    state: "kept",
    message: "Kept from the assessment of A. The source has not been current since B.",
  };
  const waiting = { month: "2026-10", state: "waiting", message: "Not published yet. C." };
  const text = await render(month(), { sourceChecks: [kept, waiting] });
  assert.match(text, /2026-09\. Kept from the assessment of A\. The source has not been current since B\./);
  assert.match(text, /2026-10\. Not published yet\. C\./);
  assert.doesNotMatch(await render(month()), /Kept from/);
  assert.match(await render(null, { sourceChecks: [waiting] }), /Not published yet/);
});

test("an unusable profile is announced above results and without any", async () => {
  const assessmentsStopped = { reason: "profile_invalid", message: "Profile broken, first seen D." };
  for (const row of [month(), null]) {
    const text = await render(row, { assessmentsStopped });
    assert.match(text, /Assessments have stopped\. Profile broken, first seen D\./);
  }
  assert.doesNotMatch(await render(month()), /Assessments have stopped/);
});
