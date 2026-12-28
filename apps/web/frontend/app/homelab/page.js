import { AppShell } from "@/components/app-shell";
import { RendererDiscovery } from "@/components/renderer-discovery";
import {
  getCurrentUser,
  getHaActionProposals,
  getHaActions,
  getHaActionsStatus,
  getHaBridgeStatus,
  getHaEntities,
  getHaMqttStatus,
  getHaPolicies,
  getHomelabRoi,
  getHomelabWorkloads,
} from "@/lib/backend";
import { getWebRendererDiscovery } from "@/lib/renderer-discovery";
import { HomelabCostBenefitPanel } from "@/components/homelab-cost-benefit-panel";
import { ResponsiveTable } from "@/components/responsive-table";
import { roleOf } from "@/lib/role";

function formatTimestamp(ts) {
  if (!ts) return "—";
  const d = new Date(ts);
  return isNaN(d) ? ts : d.toLocaleString("en-IE", { dateStyle: "short", timeStyle: "short" });
}

function noticeCopy(notice, actionId) {
  switch (notice) {
    case "approval-approved":
      return actionId ? `Approval ${actionId} approved.` : "Approval approved.";
    case "approval-dismissed":
      return actionId ? `Approval ${actionId} dismissed.` : "Approval dismissed.";
    case "approval-resolution-failed":
      return "Could not resolve the approval request.";
    default:
      return "";
  }
}

function formatCost(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return "—";
  }
  return number.toFixed(2);
}

function formatPercent(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return "—";
  }
  return `${(number * 100).toFixed(1)}%`;
}

function formatRatio(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return "—";
  }
  return number.toFixed(4);
}

function summarizeWorkloads(rows) {
  const sorted = [...rows].sort((left, right) => Number(right.est_monthly_cost || 0) - Number(left.est_monthly_cost || 0));
  const totalEstimatedCost = rows.reduce((sum, row) => sum + Number(row.est_monthly_cost || 0), 0);
  return {
    sorted,
    totalEstimatedCost,
    topWorkloads: sorted.slice(0, 5),
  };
}

const CLASS_LABELS = {
  sensor: "Sensor",
  binary_sensor: "Binary Sensor",
  switch: "Switch",
  light: "Light",
  climate: "Climate",
  cover: "Cover",
  fan: "Fan",
  lock: "Lock",
  media_player: "Media Player",
  other: "Other",
};

export default async function HomelabPage(props) {
  const searchParams = await props.searchParams;
  const [
    user,
    discovery,
    entities,
    bridge,
    mqtt,
    policies,
    actions,
    actionsStatus,
    proposals,
    homelabRoiRows,
    workloads,
  ] = await Promise.all([
    getCurrentUser(),
    getWebRendererDiscovery(),
    getHaEntities(),
    getHaBridgeStatus(),
    getHaMqttStatus(),
    getHaPolicies(),
    getHaActions(),
    getHaActionsStatus(),
    getHaActionProposals(),
    getHomelabRoi(),
    getHomelabWorkloads(),
  ]);
  const pendingProposals = proposals.filter((proposal) => proposal.status === "pending");
  const canManageApprovals = roleOf(user) !== "reader";
  const notice = noticeCopy(searchParams?.notice, searchParams?.action_id);
  const homelabRoi = homelabRoiRows[0] || null;
  const workloadSummary = summarizeWorkloads(workloads);

  return (
    <AppShell
      currentPath="/homelab"
      user={user}
      title="Homelab"
      eyebrow="Home Assistant Integration"
      lede="Live entity state from Home Assistant via WebSocket subscription."
    >
      <section className="stack">
        {notice ? <div className={searchParams?.notice === "approval-resolution-failed" ? "errorBanner" : "successBanner"}>{notice}</div> : null}
        <RendererDiscovery
          title="Published homelab views"
          eyebrow="Web renderer discovery"
          descriptors={discovery.homelab}
        />

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">WebSocket Bridge</div>
              <h2>Live Subscription</h2>
            </div>
            {bridge.enabled ? (
              <span className={`statusPill ${bridge.connected ? "positive" : "negative"}`}>
                {bridge.connected ? "Connected" : "Disconnected"}
              </span>
            ) : (
              <span className="statusPill">Not configured</span>
            )}
          </div>
          <dl className="kvGrid">
            <dt>Status</dt>
            <dd>
              {bridge.enabled
                ? bridge.connected
                  ? "Live — receiving state_changed events"
                  : `Reconnecting (attempt ${bridge.reconnect_count})`
                : "Set HOMELAB_ANALYTICS_HA_URL and HOMELAB_ANALYTICS_HA_TOKEN to enable"}
            </dd>
            <dt>Last sync</dt>
            <dd>{formatTimestamp(bridge.last_sync_at)}</dd>
            {bridge.enabled && (
              <>
                <dt>Reconnects</dt>
                <dd>{bridge.reconnect_count}</dd>
              </>
            )}
          </dl>
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">MQTT Publisher</div>
              <h2>Published Entities</h2>
            </div>
            {mqtt.enabled ? (
              <span className={`statusPill ${mqtt.connected ? "positive" : "negative"}`}>
                {mqtt.connected ? "Publishing" : "Disconnected"}
              </span>
            ) : (
              <span className="statusPill">Not configured</span>
            )}
          </div>
          <dl className="kvGrid">
            <dt>Status</dt>
            <dd>
              {mqtt.enabled
                ? mqtt.connected
                  ? `Publishing ${mqtt.entity_count} entities to HA, including ${mqtt.contract_entity_count} contract-backed ${mqtt.contract_entity_count === 1 ? "summary" : "summaries"}`
                  : "Connecting to MQTT broker…"
                : "Set HOMELAB_ANALYTICS_HA_MQTT_BROKER_URL to enable"}
            </dd>
            <dt>Last publish</dt>
            <dd>{formatTimestamp(mqtt.last_publish_at)}</dd>
            {mqtt.enabled && (
              <>
                <dt>Publish count</dt>
                <dd>{mqtt.publish_count}</dd>
                <dt>Entities</dt>
                <dd>{mqtt.entity_count}</dd>
                <dt>Contract summaries</dt>
                <dd>{mqtt.contract_entity_count}</dd>
                <dt>Publications</dt>
                <dd>{mqtt.publication_keys.length}</dd>
              </>
            )}
          </dl>
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Policy Evaluation</div>
              <h2>Platform Policies</h2>
            </div>
            <span className="statusPill">{policies.length} policies</span>
          </div>
          {policies.length === 0 ? (
            <div className="empty">No policies evaluated.</div>
          ) : (
            <ResponsiveTable
              label="Platform Policies"
              rows={policies}
              rowKey="id"
              columns={[
                { key: "name", header: "Policy", primary: true },
                { key: "description", header: "Description" },
                {
                  key: "verdict",
                  header: "Verdict",
                  cell: (policy) => (
                    <span
                      className={`statusPill ${
                        policy.verdict === "ok"
                          ? "positive"
                          : policy.verdict === "breach"
                          ? "negative"
                          : policy.verdict === "warning"
                          ? "warning"
                          : ""
                      }`}
                    >
                      {policy.verdict}
                    </span>
                  )
                },
                { key: "value", header: "Value", cell: (policy) => policy.value ?? "—" },
                {
                  key: "evaluated_at",
                  header: "Evaluated",
                  cell: (policy) => formatTimestamp(policy.evaluated_at)
                },
              ]}
            />
          )}
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Action Dispatch</div>
              <h2>Outbound Actions</h2>
            </div>
            {actionsStatus.enabled ? (
              <span className={`statusPill ${actionsStatus.error_count > 0 ? "warning" : "positive"}`}>
                {actionsStatus.dispatch_count} dispatches
              </span>
            ) : (
              <span className="statusPill">Not configured</span>
            )}
          </div>
          <dl className="kvGrid">
            <dt>Status</dt>
            <dd>
              {actionsStatus.enabled
                ? `Tracking ${actionsStatus.tracked_policies} policies`
                : "Set HOMELAB_ANALYTICS_HA_URL and HOMELAB_ANALYTICS_HA_TOKEN to enable"}
            </dd>
            <dt>Last dispatch</dt>
            <dd>{formatTimestamp(actionsStatus.last_dispatch_at)}</dd>
            {actionsStatus.enabled && (
              <>
                <dt>Errors</dt>
                <dd>{actionsStatus.error_count}</dd>
                <dt>Approval queue</dt>
                <dd>
                  {actionsStatus.approval_pending_count} pending / {actionsStatus.approval_tracked_count} tracked
                </dd>
              </>
            )}
          </dl>
          {actions.length > 0 && (
            <ResponsiveTable
              label="Outbound Actions"
              rows={actions}
              rowKey={(action, idx) => `${action.timestamp}-${idx}`}
              columns={[
                { key: "timestamp", header: "Time", cell: (action) => formatTimestamp(action.timestamp) },
                { key: "policy_name", header: "Policy", primary: true },
                {
                  key: "action_class",
                  header: "Class",
                  cell: (action) => <span className="statusPill">{action.action_class}</span>
                },
                {
                  key: "action_type",
                  header: "Type",
                  cell: (action) => <code className="mono">{action.action_type}</code>
                },
                {
                  key: "verdict",
                  header: "Verdict",
                  cell: (action) => (
                    <span
                      className={`statusPill ${
                        action.verdict === "ok"
                          ? "positive"
                          : action.verdict === "breach"
                          ? "negative"
                          : action.verdict === "warning"
                          ? "warning"
                          : ""
                      }`}
                    >
                      {action.previous_verdict ?? "—"} → {action.verdict}
                    </span>
                  )
                },
                {
                  key: "result",
                  header: "Result",
                  cell: (action) => (
                    <span
                      className={`statusPill ${
                        action.result === "success" || action.result === "dismissed" || action.result === "approved"
                          ? "positive"
                          : action.result === "failure"
                          ? "negative"
                          : ""
                      }`}
                    >
                      {action.result}
                    </span>
                  )
                },
              ]}
            />
          )}
          {pendingProposals.length > 0 && (
            <ResponsiveTable
              label="Actions waiting for approval"
              rows={pendingProposals}
              rowKey="action_id"
              columns={[
                { key: "created_at", header: "Time", cell: (proposal) => formatTimestamp(proposal.created_at) },
                { key: "policy_name", header: "Policy", primary: true },
                {
                  key: "verdict",
                  header: "Verdict",
                  cell: (proposal) => <span className="statusPill warning">{proposal.verdict}</span>
                },
                {
                  key: "status",
                  header: "Status",
                  cell: (proposal) => (
                    <span className={`statusPill ${proposal.status === "pending" ? "warning" : "positive"}`}>
                      {proposal.status}
                    </span>
                  )
                },
                {
                  key: "target",
                  header: "Target",
                  cell: (proposal) => (
                    <code className="mono">
                      {proposal.metadata?.approval_action
                        ? `${proposal.metadata.approval_action.domain}.${proposal.metadata.approval_action.service}`
                        : "—"}
                    </code>
                  )
                },
                ...(canManageApprovals
                  ? [
                      {
                        key: "actions",
                        header: "Actions",
                        hideLabel: true,
                        cell: (proposal) => (
                          <div className="buttonRow">
                            <form action={`/homelab/actions/proposals/${proposal.action_id}/approve`} method="post">
                              <button className="primaryButton inlineButton" type="submit">
                                Approve
                              </button>
                            </form>
                            <form action={`/homelab/actions/proposals/${proposal.action_id}/dismiss`} method="post">
                              <button className="ghostButton inlineButton" type="submit">
                                Dismiss
                              </button>
                            </form>
                          </div>
                        ),
                      },
                    ]
                  : []),
              ]}
            />
          )}
        </article>

        <article className="panel section" id="value-loop">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Value Loop</div>
              <h2>Homelab ROI</h2>
            </div>
            <span
              className={`statusPill ${
                homelabRoi?.roi_state === "needs_action"
                  ? "negative"
                  : homelabRoi?.roi_state === "warning"
                    ? "warning"
                    : homelabRoi?.roi_state === "good"
                      ? "positive"
                      : ""
              }`}
            >
              {homelabRoi?.roi_state || "No data"}
            </span>
          </div>
          <p className="muted">{homelabRoi?.decision_cue || "No homelab ROI rows are published yet."}</p>
          <HomelabCostBenefitPanel />
          <dl className="kvGrid">
            <dt>Healthy services</dt>
            <dd>{homelabRoi?.healthy_service_count ?? "—"}</dd>
            <dt>Needs attention</dt>
            <dd>{homelabRoi?.needs_attention_count ?? "—"}</dd>
            <dt>Tracked workloads</dt>
            <dd>{homelabRoi?.tracked_workload_count ?? workloads.length}</dd>
            <dt>Estimated monthly workload cost</dt>
            <dd>{formatCost(homelabRoi?.monthly_workload_cost ?? workloadSummary.totalEstimatedCost)}</dd>
          </dl>
          <dl className="kvGrid">
            <dt>Healthy service share</dt>
            <dd>{formatPercent(homelabRoi?.healthy_service_share)}</dd>
            <dt>Cost per healthy service</dt>
            <dd>{formatCost(homelabRoi?.cost_per_healthy_service)}</dd>
            <dt>Cost per tracked workload</dt>
            <dd>{formatCost(homelabRoi?.cost_per_tracked_workload)}</dd>
            <dt>ROI score</dt>
            <dd>{formatRatio(homelabRoi?.roi_score)}</dd>
            <dt>Highest-cost share</dt>
            <dd>{formatPercent(homelabRoi?.largest_workload_share)}</dd>
          </dl>
          {workloadSummary.topWorkloads.length === 0 ? (
            <div className="empty">No published workload cost rows yet.</div>
          ) : (
            <ResponsiveTable
              label="Homelab ROI"
              rows={workloadSummary.topWorkloads}
              rowKey="workload_id"
              columns={[
                {
                  key: "workload",
                  header: "Workload",
                  primary: true,
                  cell: (row) => row.display_name || row.workload_id
                },
                { key: "host", header: "Host", cell: (row) => row.host || "—" },
                { key: "cpu", header: "Avg CPU", align: "end", cell: (row) => row.avg_cpu_pct_7d ?? "—" },
                { key: "memory", header: "Avg Memory", align: "end", cell: (row) => row.avg_mem_gb_7d ?? "—" },
                { key: "reading_count_7d", header: "Readings", align: "end" },
                {
                  key: "cost",
                  header: "Estimated monthly cost",
                  align: "end",
                  cell: (row) => formatCost(row.est_monthly_cost)
                },
              ]}
            />
          )}
        </article>

        <article className="panel section">
          <div className="sectionHeader">
            <div>
              <div className="eyebrow">Entity State</div>
              <h2>HA Entities</h2>
            </div>
            <span className="statusPill">{entities.length} entities</span>
          </div>

          {entities.length === 0 ? (
            <div className="empty">
              No entities ingested yet. Upload a Home Assistant{" "}
              <code>/api/states</code> export via the{" "}
              <a href="/upload">Upload page</a>.
            </div>
          ) : (
            <ResponsiveTable
              label="HA Entities"
              rows={entities}
              rowKey="entity_id"
              columns={[
                {
                  key: "entity_id",
                  header: "Entity ID",
                  primary: true,
                  cell: (entity) => <code className="mono">{entity.entity_id}</code>
                },
                { key: "friendly_name", header: "Friendly Name", cell: (entity) => entity.friendly_name || "—" },
                {
                  key: "entity_class",
                  header: "Class",
                  cell: (entity) => (
                    <span className="statusPill">{CLASS_LABELS[entity.entity_class] || entity.entity_class}</span>
                  )
                },
                { key: "last_state", header: "State", cell: (entity) => entity.last_state ?? "—" },
                { key: "unit", header: "Unit", cell: (entity) => entity.unit || "—" },
                { key: "area", header: "Area", cell: (entity) => entity.area || "—" },
                { key: "last_seen", header: "Last Seen", cell: (entity) => formatTimestamp(entity.last_seen) },
              ]}
            />
          )}
        </article>
      </section>
    </AppShell>
  );
}
