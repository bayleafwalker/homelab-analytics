"use client";

import Link from "next/link";
import { useState } from "react";
import { ResponsiveTable } from "@/components/responsive-table";

function fmt(val) {
  if (val == null) return "—";
  return Number(val).toLocaleString("en-IE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function ExpenseShockPanel() {
  const [open, setOpen] = useState(false);
  const [pct, setPct] = useState("");
  const [label, setLabel] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [cashflow, setCashflow] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    setCashflow(null);

    const pctDecimal = (parseFloat(pct) / 100).toFixed(6);
    const body = { expense_pct_delta: pctDecimal };
    if (label) body.label = label;

    try {
      const res = await fetch("/api/scenarios/expense-shock", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        setError(err.detail || "Failed to create scenario.");
        return;
      }
      const data = await res.json();
      setResult(data);

      const cfRes = await fetch(`/api/scenarios/${data.scenario_id}/cashflow`);
      if (cfRes.ok) {
        setCashflow(await cfRes.json());
      }
    } catch {
      setError("Network error — could not reach API.");
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setPct("");
    setLabel("");
    setResult(null);
    setCashflow(null);
    setError(null);
  }

  const pctNum = parseFloat(pct);
  const isIncrease = !isNaN(pctNum) && pctNum > 0;

  return (
    <article id="expense-shock" className="panel section">
      <div className="sectionHeader">
        <div>
          <div className="eyebrow">Monthly finance handoff</div>
          <h2>Expense shock what-if</h2>
        </div>
        <button
          className="ghostButton"
          type="button"
          onClick={() => { setOpen((o) => !o); if (open) reset(); }}
        >
          {open ? "Close" : "Run scenario"}
        </button>
      </div>

      {!open && (
        <p className="lede">
          Start here from the monthly finance surface to model how a broad expense change moves baseline, projected, and delta cashflow outcomes.
        </p>
      )}

      {open && (
        <>
          <form className="formGrid fourCol" onSubmit={handleSubmit}>
            <div className="field">
              <label htmlFor="expense-pct">Expense change (%)</label>
              <input
                id="expense-pct"
                type="number"
                step="0.1"
                placeholder="e.g. 10 or -5"
                value={pct}
                onChange={(e) => setPct(e.target.value)}
                required
              />
              <span className="fieldHint">Positive = cost increase, negative = deflation</span>
            </div>
            <div className="field">
              <label htmlFor="expense-label">Label (optional)</label>
              <input
                id="expense-label"
                type="text"
                placeholder="e.g. Tariff shock 2026"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
              />
            </div>
            <div className="field" style={{ display: "flex", alignItems: "flex-end", gap: "8px" }}>
              <button className="primaryButton" type="submit" disabled={loading || !pct}>
                {loading ? "Running…" : "Run"}
              </button>
              <button className="ghostButton" type="button" onClick={reset}>
                Reset
              </button>
            </div>
          </form>

          {error && <div className="errorBanner">{error}</div>}

          {result && (
            <div className="stack" style={{ marginTop: "1rem" }}>
              <div className="metaGrid">
                <div className="metaItem">
                  <div className="metricLabel">Expense change</div>
                  <div className={`metricValue ${isIncrease ? "status-failed" : ""}`}>
                    {pctNum >= 0 ? "+" : ""}{pctNum.toFixed(1)}%
                  </div>
                </div>
                <div className="metaItem">
                  <div className="metricLabel">Baseline monthly expense</div>
                  <div className="metricValue">{fmt(result.baseline_monthly_expense)}</div>
                </div>
                <div className="metaItem">
                  <div className="metricLabel">New monthly expense</div>
                  <div className={`metricValue ${isIncrease ? "status-failed" : ""}`}>
                    {fmt(result.new_monthly_expense)}
                  </div>
                </div>
                <div className="metaItem">
                  <div className="metricLabel">Annual additional cost</div>
                  <div className={`metricValue ${Number(result.annual_additional_cost) > 0 ? "status-failed" : ""}`}>
                    {Number(result.annual_additional_cost) > 0 ? "+" : ""}{fmt(result.annual_additional_cost)}
                  </div>
                </div>
                {result.months_until_deficit != null && (
                  <div className="metaItem">
                    <div className="metricLabel">Months until deficit</div>
                    <div className="metricValue status-failed">{result.months_until_deficit}</div>
                  </div>
                )}
                {result.months_until_deficit == null && isIncrease && (
                  <div className="metaItem">
                    <div className="metricLabel">Deficit risk</div>
                    <div className="metricValue" style={{ color: "var(--ok)" }}>None (income covers new expenses)</div>
                  </div>
                )}
              </div>

              {cashflow && cashflow.cashflow_rows && cashflow.cashflow_rows.length > 0 && (
                <div style={{ marginTop: "1rem" }}>
                  <ResponsiveTable
                    label="Expense shock what-if"
                    rows={cashflow.cashflow_rows}
                    rowKey="period"
                    columns={[
                      { key: "period", header: "Period" },
                      { key: "projected_month", header: "Month", primary: true },
                      {
                        key: "baseline_income",
                        header: "Income",
                        align: "end",
                        cell: (row) => fmt(row.baseline_income)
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
                </div>
              )}

              {cashflow && cashflow.assumptions && cashflow.assumptions.length > 0 && (
                <details style={{ marginTop: "0.75rem" }}>
                  <summary style={{ cursor: "pointer", color: "var(--text-2)" }}>Assumptions</summary>
                  <div style={{ marginTop: "0.5rem" }}>
                    <ResponsiveTable
                      label="Assumptions"
                      rows={cashflow.assumptions}
                      rowKey={(a, i) => i}
                      columns={[
                        { key: "assumption_key", header: "Parameter", primary: true },
                        { key: "baseline", header: "Baseline", align: "end", cell: (a) => a.baseline_value },
                        { key: "override", header: "Override", align: "end", cell: (a) => a.override_value },
                        { key: "unit", header: "Unit", cell: (a) => a.unit || "—" },
                      ]}
                    />
                  </div>
                </details>
              )}

              <div className="sectionHeader" style={{ marginTop: "1rem" }}>
                <div>
                  <div className="eyebrow">Next step</div>
                  <p className="muted" style={{ margin: "4px 0 0" }}>
                    {result.is_stale
                      ? "This scenario rests on stale inputs. Refresh the source before acting on it."
                      : "The scenario is saved. Open it to compare against other what-ifs or revisit it later."}
                  </p>
                </div>
              </div>
              <div className="buttonRow">
                {result.is_stale ? (
                  <Link className="primaryButton" href="/sources">
                    Refresh stale sources
                  </Link>
                ) : null}
                <Link
                  className={result.is_stale ? "ghostButton" : "primaryButton"}
                  href={`/scenarios/${encodeURIComponent(result.scenario_id)}`}
                >
                  Open saved scenario
                </Link>
                <Link
                  className="ghostButton"
                  href={`/scenarios/compare?left=${encodeURIComponent(result.scenario_id)}`}
                >
                  Compare scenarios
                </Link>
              </div>
            </div>
          )}
        </>
      )}
    </article>
  );
}
