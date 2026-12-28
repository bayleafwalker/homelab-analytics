"use client";

import Link from "next/link";
import { useState } from "react";
import { ResponsiveTable } from "@/components/responsive-table";

function fmt(val) {
  if (val == null) return "—";
  return Number(val).toLocaleString("en-IE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function HomelabCostBenefitPanel() {
  const [open, setOpen] = useState(false);
  const [monthlyCostDelta, setMonthlyCostDelta] = useState("");
  const [label, setLabel] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [compareHref, setCompareHref] = useState("");
  const [comparePartnerId, setComparePartnerId] = useState("");
  const [compareSetSaving, setCompareSetSaving] = useState(false);
  const [compareSetError, setCompareSetError] = useState("");
  const [compareSetSavedLabel, setCompareSetSavedLabel] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    setComparison(null);
    setCompareHref("");
    setComparePartnerId("");
    setCompareSetSaving(false);
    setCompareSetError("");
    setCompareSetSavedLabel("");

    const body = { monthly_cost_delta: monthlyCostDelta };
    if (label) body.label = label;

    try {
      const res = await fetch("/api/scenarios/homelab-cost-benefit", {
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

      const comparisonRes = await fetch(`/api/scenarios/${data.scenario_id}/comparison`);
      if (comparisonRes.ok) {
        setComparison(await comparisonRes.json());
      }

      const scenariosRes = await fetch("/api/scenarios");
      if (scenariosRes.ok) {
        const scenariosPayload = await scenariosRes.json();
        const partnerScenario = (scenariosPayload.rows || []).find(
          (scenario) => scenario.scenario_id !== data.scenario_id,
        );
        if (partnerScenario?.scenario_id) {
          setComparePartnerId(partnerScenario.scenario_id);
          setCompareHref(
            `/scenarios/compare?left=${encodeURIComponent(data.scenario_id)}&right=${encodeURIComponent(partnerScenario.scenario_id)}`,
          );
        } else {
          setComparePartnerId("");
          setCompareHref(`/scenarios/compare?left=${encodeURIComponent(data.scenario_id)}`);
        }
      } else {
        setComparePartnerId("");
        setCompareHref(`/scenarios/compare?left=${encodeURIComponent(data.scenario_id)}`);
      }
    } catch {
      setError("Network error — could not reach API.");
    } finally {
      setLoading(false);
    }
  }

  function reset() {
    setMonthlyCostDelta("");
    setLabel("");
    setResult(null);
    setComparison(null);
    setCompareHref("");
    setComparePartnerId("");
    setCompareSetSaving(false);
    setCompareSetError("");
    setCompareSetSavedLabel("");
    setError(null);
  }

  async function handleSaveCompareSet() {
    if (!result?.scenario_id || !comparePartnerId || compareSetSaving) {
      return;
    }
    setCompareSetSaving(true);
    setCompareSetError("");
    setCompareSetSavedLabel("");

    try {
      const response = await fetch("/api/scenarios/compare-sets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          left_scenario_id: result.scenario_id,
          right_scenario_id: comparePartnerId,
          label: `Homelab compare: ${result.label || result.scenario_id}`,
        }),
      });

      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        setCompareSetError(err.detail || "Failed to save compare set.");
        return;
      }

      const savedSet = await response.json();
      setCompareSetSavedLabel(savedSet.label || "Saved compare set");
    } catch {
      setCompareSetError("Network error — could not reach API.");
    } finally {
      setCompareSetSaving(false);
    }
  }

  const deltaValue = Number(monthlyCostDelta);
  const isSavings = Number.isFinite(deltaValue) && deltaValue < 0;

  return (
    <div
      style={{
        marginTop: "1rem",
        padding: "1rem",
        background: "var(--surface-1)",
        border: "1px solid var(--line)",
        borderRadius: "16px",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "12px",
          marginBottom: open ? "0.85rem" : 0,
        }}
      >
        <div>
          <div className="eyebrow">Scenario</div>
          <strong>Homelab cost/benefit</strong>
        </div>
        <button
          className="ghostButton"
          type="button"
          onClick={() => {
            setOpen((current) => !current);
            if (open) reset();
          }}
        >
          {open ? "Close" : "Run scenario"}
        </button>
      </div>

      {!open && (
        <p className="muted" style={{ margin: 0 }}>
          Model the cost impact of a monthly homelab change against the current ROI report.
        </p>
      )}

      {open && (
        <>
          <form className="formGrid threeCol" onSubmit={handleSubmit}>
            <div className="field">
              <label htmlFor="homelab-monthly-cost-delta">Monthly cost delta</label>
              <input
                id="homelab-monthly-cost-delta"
                type="number"
                step="0.01"
                placeholder="e.g. -12.50"
                value={monthlyCostDelta}
                onChange={(e) => setMonthlyCostDelta(e.target.value)}
                required
              />
              <span className="fieldHint">Negative = savings, positive = additional spend</span>
            </div>
            <div className="field">
              <label htmlFor="homelab-scenario-label">Label (optional)</label>
              <input
                id="homelab-scenario-label"
                type="text"
                placeholder="e.g. Storage consolidation"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
              />
            </div>
            <div className="field" style={{ display: "flex", alignItems: "flex-end", gap: "8px" }}>
              <button className="primaryButton" type="submit" disabled={loading || !monthlyCostDelta}>
                {loading ? "Running…" : "Run"}
              </button>
              <button className="ghostButton" type="button" onClick={reset}>
                Reset
              </button>
            </div>
          </form>

          {error && <div className="errorBanner" style={{ marginTop: "0.75rem" }}>{error}</div>}

          {result && (
            <div style={{ marginTop: "1rem" }}>
              {(result.is_stale || comparison?.is_stale) && (
                <div className="errorBanner" style={{ marginBottom: "0.75rem" }}>
                  This scenario was computed against an older data run — results may be outdated.
                </div>
              )}

              <div className="metaGrid" style={{ marginBottom: "1rem" }}>
                <div className="metaItem">
                  <div className="metricLabel">Monthly cost delta</div>
                  <div className={`metricValue ${isSavings ? "status-completed" : "status-failed"}`}>
                    {deltaValue >= 0 ? "+" : ""}
                    {fmt(result.monthly_cost_delta)}
                  </div>
                </div>
                <div className="metaItem">
                  <div className="metricLabel">Baseline monthly cost</div>
                  <div className="metricValue">{fmt(result.baseline_monthly_cost)}</div>
                </div>
                <div className="metaItem">
                  <div className="metricLabel">New monthly cost</div>
                  <div className={`metricValue ${isSavings ? "status-completed" : "status-failed"}`}>
                    {fmt(result.new_monthly_cost)}
                  </div>
                </div>
                <div className="metaItem">
                  <div className="metricLabel">Annual cost delta</div>
                  <div className={`metricValue ${Number(result.annual_cost_delta) < 0 ? "status-completed" : "status-failed"}`}>
                    {Number(result.annual_cost_delta) >= 0 ? "+" : ""}
                    {fmt(result.annual_cost_delta)}
                  </div>
                </div>
              </div>

              <div className="buttonRow">
                <Link className="primaryButton inlineButton" href={`/scenarios/${result.scenario_id}`}>
                  View scenario
                </Link>
                <Link className="ghostButton inlineButton" href={compareHref || `/scenarios/compare?left=${encodeURIComponent(result.scenario_id)}`}>
                  Compare scenarios
                </Link>
                <button
                  className="ghostButton inlineButton"
                  type="button"
                  onClick={handleSaveCompareSet}
                  disabled={!comparePartnerId || compareSetSaving}
                >
                  {compareSetSaving ? "Saving compare set…" : "Save compare set"}
                </button>
                <button className="ghostButton inlineButton" type="button" onClick={reset}>
                  Run another
                </button>
              </div>

              {compareSetError && (
                <div className="errorBanner" style={{ marginTop: "0.75rem" }}>
                  {compareSetError}
                </div>
              )}

              {compareSetSavedLabel && (
                <div className="successBanner" style={{ marginTop: "0.75rem" }}>
                  {compareSetSavedLabel}
                </div>
              )}

              {comparison?.summary_rows?.length > 0 && (
                <div style={{ marginTop: "1rem" }}>
                  <div className="eyebrow" style={{ marginBottom: "0.35rem" }}>Cost/value summary</div>
                  <ResponsiveTable
                    label="Cost/value summary"
                    rows={comparison.summary_rows}
                    rowKey={(row, index) => index}
                    columns={[
                      {
                        key: "metric",
                        header: "Metric",
                        primary: true,
                        cell: (row, index) =>
                          row.metric || row.metric_name || row.summary_key || row.label || `metric_${index + 1}`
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
                          return value == null
                            ? "—"
                            : `${Number(value) >= 0 ? "+" : ""}${fmt(value)} ${row.unit || row.currency || ""}`.trim();
                        }
                      },
                    ]}
                  />
                </div>
              )}

              {comparison?.assumptions?.length > 0 && (
                <details style={{ marginTop: "0.75rem" }}>
                  <summary style={{ cursor: "pointer", color: "var(--text-2)" }}>Assumptions</summary>
                  <div style={{ marginTop: "0.5rem" }}>
                    <ResponsiveTable
                      label="Assumptions"
                      rows={comparison.assumptions}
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
            </div>
          )}
        </>
      )}
    </div>
  );
}
