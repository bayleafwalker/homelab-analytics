import Link from "next/link";

import { AppShell } from "@/components/app-shell";
import { ResponsiveTable } from "@/components/responsive-table";
import { scenarioCurrency } from "@/lib/currency-groups";
import {
  getCurrentUser,
  getScenarioCashflow,
  getScenarioComparison,
  getScenarioMetadata,
} from "@/lib/backend";

function fmt(val) {
  if (val == null || val === "") return "—";
  const n = Number(val);
  if (isNaN(n)) return String(val);
  return n.toLocaleString("en-IE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function deltaStyle(val) {
  if (val == null) return {};
  const n = Number(val);
  if (n < 0) return { color: "var(--ok)" };
  if (n > 0) return { color: "var(--warn)" };
  return {};
}

function sign(val) {
  const n = Number(val);
  return n >= 0 ? `+${fmt(val)}` : fmt(val);
}

export default async function ScenarioDetailPage(props) {
  const params = await props.params;
  const { scenarioId } = params;
  const user = await getCurrentUser();
  const scenario = await getScenarioMetadata(scenarioId);

  let comparison = null;
  let cashflow = null;

  if (scenario.scenario_type === "loan_what_if") {
    comparison = await getScenarioComparison(scenarioId);
  } else {
    cashflow = await getScenarioCashflow(scenarioId);
  }

  const isStale = comparison?.is_stale || cashflow?.is_stale;
  const assumptions = comparison?.assumptions || cashflow?.assumptions || [];
  const assumptionSources = (comparison ?? cashflow)?.assumptions_summary ?? null;
  const currency = scenarioCurrency(cashflow?.assumptions);
  const summaryRows = cashflow?.summary_rows || [];

  return (
    <AppShell
      currentPath="/scenarios"
      user={user}
      title={scenario.label}
      eyebrow="Scenario comparison"
      lede={isStale ? "This scenario may be stale — the underlying data has changed since it was created." : undefined}
    >
      <section className="stack">
        <div>
          <Link href="/scenarios" style={{ color: "var(--accent)" }}>
            ← Back to scenarios
          </Link>
        </div>
        <div>
          <Link href={`/scenarios/compare?left=${encodeURIComponent(scenarioId)}`} style={{ color: "var(--accent)" }}>
            Compare scenarios
          </Link>
        </div>

        {/* Loan what-if: repayment variance table */}
        {comparison?.variance_rows?.length > 0 && (
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Repayment variance</div>
                <h2>Baseline vs scenario</h2>
              </div>
            </div>
            <ResponsiveTable
              label="Repayments, baseline vs scenario"
              rows={comparison.variance_rows}
              foldable
              rowKey="period"
              columns={[
                { key: "period", header: "Period" },
                { key: "payment_date", header: "Date", primary: true },
                {
                  key: "baseline_payment",
                  header: "Baseline payment",
                  align: "end",
                  cell: (row) => `${fmt(row.baseline_payment)} ${row.currency}`
                },
                {
                  key: "scenario_payment",
                  header: "Scenario payment",
                  align: "end",
                  cell: (row) => `${fmt(row.scenario_payment)} ${row.currency}`
                },
                {
                  key: "payment_delta",
                  header: "Payment delta",
                  align: "end",
                  cell: (row) => (
                    <span style={deltaStyle(row.payment_delta)}>
                      {row.payment_delta != null ? `${sign(row.payment_delta)} ${row.currency}` : "—"}
                    </span>
                  )
                },
                {
                  key: "scenario_balance",
                  header: "Scenario balance",
                  align: "end",
                  cell: (row) => `${fmt(row.scenario_balance)} ${row.currency}`
                },
                {
                  key: "balance_delta",
                  header: "Balance delta",
                  align: "end",
                  cell: (row) => (
                    <span style={deltaStyle(row.balance_delta)}>
                      {row.balance_delta != null ? `${sign(row.balance_delta)} ${row.currency}` : "—"}
                    </span>
                  )
                },
              ]}
            />
          </article>
        )}

        {/* Income/expense shock: cashflow projection */}
        {cashflow?.cashflow_rows?.length > 0 && (
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Cashflow projection</div>
                <h2>12-month outlook</h2>
              </div>
            </div>
            <ResponsiveTable
              label="12-month outlook"
              rows={cashflow.cashflow_rows}
              rowKey="period"
              showCaption
              caption={currency ? `All amounts in ${currency}` : "Currency unknown"}
              columns={[
                { key: "period", header: "Period" },
                { key: "projected_month", header: "Month", primary: true },
                {
                  key: "baseline_income",
                  header: "Baseline income",
                  align: "end",
                  cell: (row) => fmt(row.baseline_income)
                },
                {
                  key: "scenario_income",
                  header: "Scenario income",
                  align: "end",
                  cell: (row) => fmt(row.scenario_income)
                },
                {
                  key: "baseline_expense",
                  header: "Baseline expense",
                  align: "end",
                  cell: (row) => fmt(row.baseline_expense)
                },
                {
                  key: "scenario_expense",
                  header: "Scenario expense",
                  align: "end",
                  cell: (row) => (
                    <span className={Number(row.scenario_expense) > Number(row.baseline_expense) ? "status-failed" : ""}>{fmt(row.scenario_expense)}</span>
                  )
                },
                {
                  key: "baseline_net",
                  header: "Baseline net",
                  align: "end",
                  cell: (row) => fmt(row.baseline_net)
                },
                {
                  key: "scenario_net",
                  header: "Scenario net",
                  align: "end",
                  cell: (row) => (
                    <span className={Number(row.scenario_net) < 0 ? "status-failed" : ""}>{fmt(row.scenario_net)}</span>
                  )
                },
                {
                  key: "net_delta",
                  header: "Net delta",
                  align: "end",
                  cell: (row) => {
                    const netDelta = Number(row.net_delta);
                    return (
                      <span className={netDelta < 0 ? "status-failed" : netDelta > 0 ? "status-completed" : ""}>
                        {netDelta >= 0 ? "+" : ""}
                        {fmt(row.net_delta)}
                      </span>
                    );
                  }
                },
              ]}
            />
          </article>
        )}

        {/* Homelab cost/benefit: summary-style comparison */}
        {summaryRows.length > 0 && (
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Cost/value summary</div>
                <h2>Baseline vs scenario</h2>
              </div>
            </div>
            <ResponsiveTable
              label="Summary, baseline vs scenario"
              rows={summaryRows}
              rowKey={(row, i) => i}
              columns={[
                {
                  key: "metric",
                  header: "Metric",
                  primary: true,
                  cell: (row, i) =>
                    row.metric || row.metric_name || row.summary_key || row.label || `metric_${i + 1}`
                },
                {
                  key: "baseline",
                  header: "Baseline",
                  align: "end",
                  cell: (row) => {
                    const value = row.baseline_value ?? row.baseline ?? row.baseline_metric;
                    return value == null ? "—" : `${fmt(value)} ${row.unit || row.currency || ""}`.trim();
                  }
                },
                {
                  key: "scenario",
                  header: "Scenario",
                  align: "end",
                  cell: (row) => {
                    const value = row.scenario_value ?? row.projected_value ?? row.scenario ?? row.projected_metric;
                    return value == null ? "—" : `${fmt(value)} ${row.unit || row.currency || ""}`.trim();
                  }
                },
                {
                  key: "delta",
                  header: "Delta",
                  align: "end",
                  cell: (row) => {
                    const value = row.delta_value ?? row.delta ?? row.metric_delta;
                    return (
                      <span style={deltaStyle(value)}>
                        {value == null ? "—" : `${sign(value)} ${row.unit || row.currency || ""}`.trim()}
                      </span>
                    );
                  }
                },
              ]}
            />
          </article>
        )}

        {/* Assumptions */}
        <article className="panel section">
          <div className="sectionHeader">
            <h2>Assumption sources</h2>
          </div>
          {assumptionSources === null ? (
            <p className="muted">Source freshness is unavailable.</p>
          ) : assumptionSources.length === 0 ? (
            <p className="muted">No source dependencies were recorded for this scenario.</p>
          ) : (
            <ResponsiveTable
              label="Assumption sources"
              rows={assumptionSources}
              rowKey="source_asset_id"
              columns={[
                { key: "source_asset_id", header: "Source", primary: true, rowHeader: true },
                { key: "freshness_state", header: "Freshness" },
                {
                  key: "last_ingest_at",
                  header: "Last ingest",
                  cell: (source) => source.last_ingest_at || "Unavailable"
                },
                {
                  key: "covered_through",
                  header: "Covered through",
                  cell: (source) => source.covered_through || "Unavailable"
                },
              ]}
            />
          )}
        </article>

        {assumptions.length > 0 && (
          <article className="panel section">
            <div className="sectionHeader">
              <div>
                <div className="eyebrow">Parameters</div>
                <h2>Assumptions</h2>
              </div>
            </div>
            <ResponsiveTable
              label="Assumptions"
              rows={assumptions}
              rowKey={(a, i) => i}
              columns={[
                { key: "assumption_key", header: "Parameter", primary: true },
                { key: "baseline", header: "Baseline", align: "end", cell: (a) => a.baseline_value },
                { key: "override", header: "Override", align: "end", cell: (a) => a.override_value },
                { key: "unit", header: "Unit", cell: (a) => a.unit || "—" },
              ]}
            />
          </article>
        )}
      </section>
    </AppShell>
  );
}
