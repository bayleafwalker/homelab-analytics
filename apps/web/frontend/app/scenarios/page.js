import Link from "next/link";

import { AppShell } from "@/components/app-shell";
import { ArchiveScenarioButton } from "@/components/archive-scenario-button";
import { ResponsiveTable } from "@/components/responsive-table";
import { getCurrentUser, getScenarios } from "@/lib/backend";

const TYPE_LABELS = {
  loan_what_if: "Loan what-if",
  income_change: "Income change",
  expense_shock: "Expense shock",
  tariff_shock: "Tariff shock",
  homelab_cost_benefit: "Homelab cost/benefit",
};

const TYPE_COLORS = {
  loan_what_if: "var(--accent)",
  income_change: "var(--ok)",
  expense_shock: "var(--warning)",
  tariff_shock: "var(--warning)",
  homelab_cost_benefit: "var(--accent-2)",
};

function typeBadge(type) {
  return (
    <span
      style={{
        display: "inline-block",
        padding: "2px 8px",
        borderRadius: "4px",
        fontSize: "0.75rem",
        background: TYPE_COLORS[type] || "var(--surface-2)",
        color: "var(--bg)",
        fontWeight: 600,
        letterSpacing: "0.03em",
      }}
    >
      {TYPE_LABELS[type] || type}
    </span>
  );
}

export default async function ScenariosPage() {
  const user = await getCurrentUser();
  const scenarios = await getScenarios();

  return (
    <AppShell
      currentPath="/scenarios"
      user={user}
      title="Scenarios"
      eyebrow="Simulation History"
      lede="All active what-if scenarios. Click a label to view the comparison, or archive to remove it from this list."
    >
      <section className="stack">
        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Workflow</div>
              <h2>Compare saved scenarios</h2>
            </div>
          </div>
          <p className="muted">
            Open the side-by-side comparison view to inspect assumptions and outputs for two saved scenarios.
          </p>
          <Link href="/scenarios/compare" style={{ color: "var(--accent)" }}>
            Compare scenarios
          </Link>
        </article>

        <article className="panel section">
          {scenarios.length === 0 ? (
            <p className="muted">
              No active scenarios. Create one from the Loans or Reports pages.
            </p>
          ) : (
            <ResponsiveTable
              label="Scenarios"
              rows={scenarios}
              rowKey="scenario_id"
              columns={[
                { key: "type", header: "Type", cell: (row) => typeBadge(row.scenario_type) },
                {
                  key: "label",
                  header: "Label",
                  primary: true,
                  cell: (row) => (
                    <Link href={`/scenarios/${row.scenario_id}`} style={{ color: "var(--accent)" }}>
                      {row.label}
                    </Link>
                  )
                },
                { key: "subject_id", header: "Subject" },
                {
                  key: "created",
                  header: "Created",
                  cell: (row) => (row.created_at ? row.created_at.slice(0, 10) : "—")
                },
                {
                  key: "archive",
                  header: "",
                  hideLabel: true,
                  cell: (row) => <ArchiveScenarioButton scenarioId={row.scenario_id} />
                },
              ]}
            />
          )}
        </article>
      </section>
    </AppShell>
  );
}
