"""The chart-derived appservice proposal manifests stay in sync with the chart."""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PROPOSALS = ROOT / "docs" / "notes" / "appservice-proposals"
sys.path.insert(0, str(ROOT / "scripts"))

import render_appservice_proposals as render  # noqa: E402


def test_dashboard_proposal_matches_chart_dashboard() -> None:
    assert render.DASHBOARD_PROPOSAL.read_text() == render.render_dashboard_proposal(), (
        "run: python scripts/render_appservice_proposals.py"
    )


def test_dashboard_proposal_disables_flux_substitution() -> None:
    configmap = yaml.safe_load(render.DASHBOARD_PROPOSAL.read_text())

    # Flux would blank Grafana's ${datasource} variable otherwise.
    assert configmap["metadata"]["annotations"] == {
        "kustomize.toolkit.fluxcd.io/substitute": "disabled"
    }
    dashboard = json.loads(configmap["data"]["homelab-analytics-ops.json"])
    titles = {panel["title"] for panel in dashboard["panels"]}
    assert {"Off-site ship age", "Ingestion success (30d)", "HA bridge connected (30d)"} <= titles


def test_local_inference_panels_preserve_missing_telemetry() -> None:
    dashboard = json.loads(render.DASHBOARD_JSON.read_text())
    panels = {panel["title"]: panel for panel in dashboard["panels"]}
    expected = {
        "Observed model transitions (24h)": "local_inference_transitions_24h and (time() - timestamp(local_inference_transitions_24h) <= 180)",
        "Observed transition stall lower bound (24h)": "local_inference_transition_lower_bound_seconds_24h and (time() - timestamp(local_inference_transition_lower_bound_seconds_24h) <= 180)",
        "Minimum sampled free VRAM (24h)": "min_over_time(local_inference_gpu_free_bytes[24h])",
        "Local inference observation freshness": "local_inference_observations_fresh and (time() - timestamp(local_inference_observations_fresh) <= 180)",
    }
    for title, expression in expected.items():
        panel = panels[title]
        assert panel["targets"][0]["expr"] == expression
        assert panel["fieldConfig"]["defaults"]["noValue"] == "No observations"
        assert panel["fieldConfig"]["defaults"]["custom"]["spanNulls"] is False
    assert "{{desktop}}" in panels["Minimum sampled free VRAM (24h)"]["targets"][0]["legendFormat"]
    assert "{{steam}}" in panels["Minimum sampled free VRAM (24h)"]["targets"][0]["legendFormat"]


@pytest.mark.skipif(shutil.which("helm") is None, reason="helm is not installed")
def test_rules_proposal_matches_chart_slo_group() -> None:
    assert render.RULES_PROPOSAL.read_text() == render.render_rules_proposal(), (
        "run: python scripts/render_appservice_proposals.py"
    )


def test_rules_proposal_carries_new_slo_alerts() -> None:
    rule = yaml.safe_load(render.RULES_PROPOSAL.read_text())
    rules = rule["spec"]["groups"][0]["rules"]
    alerts = {entry["alert"]: entry for entry in rules if "alert" in entry}
    records = {entry["record"] for entry in rules if "record" in entry}

    assert "homelab_analytics:backup_ship_age_seconds" in records
    assert "homelab_analytics:ingestion_failures:ratio_increase1d" in records
    assert "homelab_analytics:ha_bridge_connected:ratio_avg6h" in records
    assert alerts["HomelabAnalyticsBackupShipStale"]["expr"] == (
        "homelab_analytics:backup_ship_age_seconds > 93600"
    )
    for name in (
        "HomelabAnalyticsBackupShipPending",
        "HomelabAnalyticsBackupShipStalled",
        "HomelabAnalyticsIngestionFailing",
        "HomelabAnalyticsHaBridgeDisconnected",
        "HomelabAnalyticsHaBridgeAvailabilityBurn",
        "HomelabAnalyticsHaBridgeSilent",
    ):
        assert name in alerts


def test_dedicated_key_templates_hold_placeholders_only() -> None:
    secret = yaml.safe_load((PROPOSALS / "secret-app-bundles-s3.template.yaml").read_text())
    policy = json.loads((PROPOSALS / "bucket-policy-app-bundles.template.json").read_text())

    assert secret["metadata"]["name"] == "homelab-analytics-bundles-s3"
    assert secret["stringData"] == {
        "ACCESS_KEY_ID": "REPLACE_WITH_ACCESS_KEY_ID",
        "SECRET_ACCESS_KEY": "REPLACE_WITH_SECRET_ACCESS_KEY",
    }
    assert "data" not in secret
    statements = policy["Statement"]
    assert {statement["Effect"] for statement in statements} == {"Deny"}
    for statement in statements:
        assert statement["Principal"] == {"AWS": ["REPLACE_WITH_PRINCIPAL_OF_APP_BUNDLES_KEY"]}
    confined = statements[0]["NotResource"]
    assert "arn:aws:s3:::appservice-pgdump-locked/backups/app-bundles/analytics/homelab-analytics/*" in confined


REMOVED_METRIC_NAMES = ("auth_service_tokens_total", "ingestion_duration_seconds")


def test_rules_and_dashboards_do_not_query_removed_metric_names() -> None:
    """The 0.1.6 metric removals (docs/runbooks/slo.md) break no rule or panel."""
    files = [
        ROOT / "charts" / "homelab-analytics" / "templates" / "prometheus-rule.yaml",
        *sorted((ROOT / "charts" / "homelab-analytics" / "dashboards").glob("*.json")),
        *sorted(PROPOSALS.glob("*.yaml")),
    ]
    for path in files:
        text = path.read_text()
        for name in REMOVED_METRIC_NAMES:
            # ingestion_duration_seconds_total is the replacement, not a match.
            assert not re.search(rf"\b{name}\b(?!_)", text), f"{path.name} uses {name}"
