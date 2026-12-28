export interface paths {
    "/adapters/contracts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Contract Vocabulary
         * @description Get contract vocabulary summary (directions and trust levels).
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with 'directions' and 'trust_levels' keys.
         */
        get: operations["get_contract_vocabulary_adapters_contracts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/adapters/packs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Adapter Packs
         * @description List all registered adapter packs with summary metadata.
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with 'packs' key containing list of pack summaries.
         */
        get: operations["list_adapter_packs_adapters_packs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/adapters/packs/{pack_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Adapter Pack
         * @description Get detailed information about a specific adapter pack.
         *
         *     Parameters
         *     ----------
         *     pack_key : str
         *         The pack key to retrieve.
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with pack details including adapters and renderers.
         *
         *     Raises
         *     ------
         *     HTTPException
         *         404 if the pack is not found.
         */
        get: operations["get_adapter_pack_adapters_packs__pack_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/adapters/packs/{pack_key}/config": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Pack Config
         * @description Get configuration requirements for a pack.
         *
         *     Parameters
         *     ----------
         *     pack_key : str
         *         The pack key to check.
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with credential_requirements (deduplicated and sorted),
         *         adapter_count, and renderer_count.
         *
         *     Raises
         *     ------
         *     HTTPException
         *         404 if the pack is not registered.
         */
        get: operations["get_pack_config_adapters_packs__pack_key__config_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/adapters/packs/{pack_key}/disable": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Disable Pack
         * @description Disable (deactivate) an adapter pack.
         *
         *     Parameters
         *     ----------
         *     pack_key : str
         *         The pack key to disable.
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with pack_key and active=false.
         *
         *     Raises
         *     ------
         *     HTTPException
         *         404 if the pack is not registered.
         */
        post: operations["disable_pack_adapters_packs__pack_key__disable_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/adapters/packs/{pack_key}/enable": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Enable Pack
         * @description Enable (activate) an adapter pack.
         *
         *     Parameters
         *     ----------
         *     pack_key : str
         *         The pack key to enable.
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with pack_key and active=true.
         *
         *     Raises
         *     ------
         *     HTTPException
         *         404 if the pack is not registered.
         */
        post: operations["enable_pack_adapters_packs__pack_key__enable_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/adapters/packs/{pack_key}/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Pack Health
         * @description Get health status and compatibility check for a pack.
         *
         *     Parameters
         *     ----------
         *     pack_key : str
         *         The pack key to check.
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with pack_key, active state, and compatibility check results.
         *
         *     Raises
         *     ------
         *     HTTPException
         *         404 if the pack is not registered.
         */
        get: operations["get_pack_health_adapters_packs__pack_key__health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/adapters/renderers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Renderer Manifests
         * @description List all renderer manifests from registered packs.
         *
         *     Returns
         *     -------
         *     dict[str, Any]
         *         Response with 'renderers' key containing list of renderer manifests.
         */
        get: operations["list_renderer_manifests_adapters_renderers_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/actions/proposals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Action Proposals */
        get: operations["list_action_proposals_api_actions_proposals_get"];
        put?: never;
        /** Create Action Proposal */
        post: operations["create_action_proposal_api_actions_proposals_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/actions/proposals/changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Action Proposal Changes
         * @description Cursor-paged ``resource-changes/v1`` feed of proposal history events.
         *
         *     Pass the returned ``next_cursor`` back to resume; it is always set,
         *     and equals the given cursor when nothing new has happened.
         *     ``action_id`` narrows the feed to one proposal.
         */
        get: operations["list_action_proposal_changes_api_actions_proposals_changes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/actions/proposals/{action_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Action Proposal */
        get: operations["get_action_proposal_api_actions_proposals__action_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/actions/proposals/{action_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Approve Action Proposal */
        post: operations["approve_action_proposal_api_actions_proposals__action_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/actions/proposals/{action_id}/dismiss": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Dismiss Action Proposal */
        post: operations["dismiss_action_proposal_api_actions_proposals__action_id__dismiss_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/actions/proposals/{action_id}/review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Review Action Proposal */
        get: operations["review_action_proposal_api_actions_proposals__action_id__review_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adapters/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Adapter Instance Statuses
         * @description List typed runtime status for every registered adapter instance.
         */
        get: operations["list_adapter_instance_statuses_api_adapters_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adapters/{adapter_key}/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Adapter Instance Status
         * @description Return the typed runtime status for a single adapter instance.
         *
         *     Raises
         *     ------
         *     HTTPException
         *         404 if the adapter_key is not registered as a live instance.
         */
        get: operations["get_adapter_instance_status_api_adapters__adapter_key__status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent/catalog": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Agent Tool Catalog */
        get: operations["get_agent_tool_catalog_api_agent_catalog_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent/manifest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Agent Capability Manifest */
        get: operations["get_agent_capability_manifest_api_agent_manifest_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent/principals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Agent Principals */
        get: operations["get_agent_principals_api_agent_principals_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent/semantic-index": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Agent Semantic Index */
        get: operations["get_agent_semantic_index_api_agent_semantic_index_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent/semantic-index/{publication_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Agent Semantic Index Entry */
        get: operations["get_agent_semantic_index_entry_api_agent_semantic_index__publication_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/assistant/answer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Answer Assistant */
        get: operations["answer_assistant_api_assistant_answer_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/briefing": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Briefing */
        get: operations["get_briefing_api_briefing_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/categories": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Categories */
        get: operations["list_categories_api_categories_get"];
        put?: never;
        /** Create Category */
        post: operations["create_category_api_categories_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/actions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Actions */
        get: operations["get_actions_api_ha_actions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/actions/proposals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Action Proposals */
        get: operations["get_action_proposals_api_ha_actions_proposals_get"];
        put?: never;
        /** Create Action Proposal */
        post: operations["create_action_proposal_api_ha_actions_proposals_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/actions/proposals/{action_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Action Proposal */
        get: operations["get_action_proposal_api_ha_actions_proposals__action_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/actions/proposals/{action_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Approve Action Proposal */
        post: operations["approve_action_proposal_api_ha_actions_proposals__action_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/actions/proposals/{action_id}/dismiss": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Dismiss Action Proposal */
        post: operations["dismiss_action_proposal_api_ha_actions_proposals__action_id__dismiss_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/actions/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Actions Status */
        get: operations["get_actions_status_api_ha_actions_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/bridge/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Bridge Status */
        get: operations["get_bridge_status_api_ha_bridge_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/entities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Ha Entities */
        get: operations["get_ha_entities_api_ha_entities_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/entities/{entity_id}/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Ha Entity History */
        get: operations["get_ha_entity_history_api_ha_entities__entity_id__history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/ingest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Ha States */
        post: operations["ingest_ha_states_api_ha_ingest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/metrics/current-month/electricity-cost": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Current Month Electricity Cost */
        get: operations["get_current_month_electricity_cost_api_ha_metrics_current_month_electricity_cost_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/metrics/current-month/net-cashflow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Current Month Net Cashflow */
        get: operations["get_current_month_net_cashflow_api_ha_metrics_current_month_net_cashflow_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/metrics/next-loan-payment": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Next Loan Payment Amount */
        get: operations["get_next_loan_payment_amount_api_ha_metrics_next_loan_payment_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/mqtt/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Mqtt Status */
        get: operations["get_mqtt_status_api_ha_mqtt_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/policies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Policies */
        get: operations["get_policies_api_ha_policies_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/policies/authority": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Policy Authority
         * @description Effective registry-policy authority: registry, snapshot, or
         *     unavailable, with snapshot version and last error for diagnostics.
         */
        get: operations["get_policy_authority_api_ha_policies_authority_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/policies/evaluate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Evaluate Policies */
        post: operations["evaluate_policies_api_ha_policies_evaluate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ha/policies/{policy_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Policy By Id */
        get: operations["get_policy_by_id_api_ha_policies__policy_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/homelab/backups": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Backup Freshness */
        get: operations["get_backup_freshness_api_homelab_backups_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/homelab/services": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Service Health */
        get: operations["get_service_health_api_homelab_services_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/homelab/storage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Storage Risk */
        get: operations["get_storage_risk_api_homelab_storage_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/homelab/workloads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Workload Cost 7D */
        get: operations["get_workload_cost_7d_api_homelab_workloads_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ingest/ha-bridge/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Ha Bridge Events */
        post: operations["ingest_ha_bridge_events_api_ingest_ha_bridge_events_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ingest/ha-bridge/heartbeat": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Ha Bridge Heartbeat */
        post: operations["ingest_ha_bridge_heartbeat_api_ingest_ha_bridge_heartbeat_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ingest/ha-bridge/registry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Ha Bridge Registry */
        post: operations["ingest_ha_bridge_registry_api_ingest_ha_bridge_registry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ingest/ha-bridge/states": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Ha Bridge States */
        post: operations["ingest_ha_bridge_states_api_ingest_ha_bridge_states_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/ingest/ha-bridge/statistics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Ha Bridge Statistics */
        post: operations["ingest_ha_bridge_statistics_api_ingest_ha_bridge_statistics_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/lineage/publication/{publication_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Publication Lineage */
        get: operations["get_publication_lineage_api_lineage_publication__publication_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Scenarios Route */
        get: operations["list_scenarios_route_api_scenarios_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/compare-sets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Scenario Compare Sets Route */
        get: operations["list_scenario_compare_sets_route_api_scenarios_compare_sets_get"];
        put?: never;
        /** Create Scenario Compare Set Route */
        post: operations["create_scenario_compare_set_route_api_scenarios_compare_sets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/compare-sets/{compare_set_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Archive Scenario Compare Set */
        delete: operations["archive_scenario_compare_set_api_scenarios_compare_sets__compare_set_id__delete"];
        options?: never;
        head?: never;
        /** Update Scenario Compare Set Route */
        patch: operations["update_scenario_compare_set_route_api_scenarios_compare_sets__compare_set_id__patch"];
        trace?: never;
    };
    "/api/scenarios/compare-sets/{compare_set_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Scenario Compare Set */
        post: operations["restore_scenario_compare_set_api_scenarios_compare_sets__compare_set_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/expense-shock": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Expense Shock */
        post: operations["create_expense_shock_api_scenarios_expense_shock_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/homelab-cost-benefit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Homelab Cost Benefit */
        post: operations["create_homelab_cost_benefit_api_scenarios_homelab_cost_benefit_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/income-change": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Income Change */
        post: operations["create_income_change_api_scenarios_income_change_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/loan-what-if": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Loan What If */
        post: operations["create_loan_what_if_api_scenarios_loan_what_if_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/tariff-shock": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create Tariff Shock */
        post: operations["create_tariff_shock_api_scenarios_tariff_shock_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/{scenario_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Scenario Metadata */
        get: operations["get_scenario_metadata_api_scenarios__scenario_id__get"];
        put?: never;
        post?: never;
        /** Archive Scenario */
        delete: operations["archive_scenario_api_scenarios__scenario_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/{scenario_id}/assumptions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Scenario Assumptions */
        get: operations["get_scenario_assumptions_api_scenarios__scenario_id__assumptions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/{scenario_id}/cashflow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Income Scenario Cashflow */
        get: operations["get_income_scenario_cashflow_api_scenarios__scenario_id__cashflow_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scenarios/{scenario_id}/comparison": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Scenario Comparison */
        get: operations["get_scenario_comparison_api_scenarios__scenario_id__comparison_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/wallboard/devices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Wallboard Devices */
        get: operations["get_wallboard_devices_api_wallboard_devices_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/wallboard/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Wallboard Events */
        get: operations["get_wallboard_events_api_wallboard_events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/wallboard/power": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Wallboard Power */
        get: operations["get_wallboard_power_api_wallboard_power_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/wallboard/services": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Wallboard Services */
        get: operations["get_wallboard_services_api_wallboard_services_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/callback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Oidc Callback */
        get: operations["oidc_callback_auth_callback_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Start Oidc Login */
        get: operations["start_oidc_login_auth_login_get"];
        put?: never;
        /** Login */
        post: operations["login_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Auth Me */
        get: operations["auth_me_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/service-tokens": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Service Tokens */
        get: operations["list_service_tokens_auth_service_tokens_get"];
        put?: never;
        /** Create Service Token Endpoint */
        post: operations["create_service_token_endpoint_auth_service_tokens_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/service-tokens/{token_id}/revoke": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Revoke Service Token Endpoint */
        post: operations["revoke_service_token_endpoint_auth_service_tokens__token_id__revoke_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/users": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Auth Users */
        get: operations["list_auth_users_auth_users_get"];
        put?: never;
        /** Create Auth User */
        post: operations["create_auth_user_auth_users_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/auth/users/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Auth User */
        patch: operations["update_auth_user_auth_users__user_id__patch"];
        trace?: never;
    };
    "/auth/users/{user_id}/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reset Auth User Password */
        post: operations["reset_auth_user_password_auth_users__user_id__password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/categories/overrides": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Category Overrides */
        get: operations["get_category_overrides_categories_overrides_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/categories/overrides/{counterparty_name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Set Category Override Endpoint */
        put: operations["set_category_override_endpoint_categories_overrides__counterparty_name__put"];
        post?: never;
        /** Delete Category Override */
        delete: operations["delete_category_override_categories_overrides__counterparty_name__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/categories/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Category Rules */
        get: operations["get_category_rules_categories_rules_get"];
        put?: never;
        /** Create Category Rule */
        post: operations["create_category_rule_categories_rules_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/categories/rules/{rule_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Category Rule */
        delete: operations["delete_category_rule_categories_rules__rule_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/column-mappings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Column Mappings */
        get: operations["list_column_mappings_config_column_mappings_get"];
        put?: never;
        /** Create Column Mapping */
        post: operations["create_column_mapping_config_column_mappings_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/column-mappings/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Preview Column Mapping */
        post: operations["preview_column_mapping_config_column_mappings_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/column-mappings/{column_mapping_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Column Mapping */
        get: operations["get_column_mapping_config_column_mappings__column_mapping_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/column-mappings/{column_mapping_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Column Mapping Archived State */
        patch: operations["set_column_mapping_archived_state_config_column_mappings__column_mapping_id__archive_patch"];
        trace?: never;
    };
    "/config/column-mappings/{column_mapping_id}/diff": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Column Mapping Diff */
        get: operations["get_column_mapping_diff_config_column_mappings__column_mapping_id__diff_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/dataset-contracts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Dataset Contracts */
        get: operations["list_dataset_contracts_config_dataset_contracts_get"];
        put?: never;
        /** Create Dataset Contract */
        post: operations["create_dataset_contract_config_dataset_contracts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/dataset-contracts/{dataset_contract_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Dataset Contract */
        get: operations["get_dataset_contract_config_dataset_contracts__dataset_contract_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/dataset-contracts/{dataset_contract_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Dataset Contract Archived State */
        patch: operations["set_dataset_contract_archived_state_config_dataset_contracts__dataset_contract_id__archive_patch"];
        trace?: never;
    };
    "/config/dataset-contracts/{dataset_contract_id}/diff": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Dataset Contract Diff */
        get: operations["get_dataset_contract_diff_config_dataset_contracts__dataset_contract_id__diff_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/execution-schedules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Execution Schedules */
        get: operations["list_execution_schedules_config_execution_schedules_get"];
        put?: never;
        /** Create Execution Schedule */
        post: operations["create_execution_schedule_config_execution_schedules_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/execution-schedules/{schedule_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Execution Schedule */
        delete: operations["delete_execution_schedule_config_execution_schedules__schedule_id__delete"];
        options?: never;
        head?: never;
        /** Update Execution Schedule */
        patch: operations["update_execution_schedule_config_execution_schedules__schedule_id__patch"];
        trace?: never;
    };
    "/config/execution-schedules/{schedule_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Execution Schedule Archived State */
        patch: operations["set_execution_schedule_archived_state_config_execution_schedules__schedule_id__archive_patch"];
        trace?: never;
    };
    "/config/extension-registry-activations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Extension Registry Activations */
        get: operations["list_extension_registry_activations_config_extension_registry_activations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/extension-registry-revisions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Extension Registry Revisions */
        get: operations["list_extension_registry_revisions_config_extension_registry_revisions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/extension-registry-revisions/{extension_registry_revision_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Extension Registry Revision */
        get: operations["get_extension_registry_revision_config_extension_registry_revisions__extension_registry_revision_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/extension-registry-sources": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Extension Registry Sources */
        get: operations["list_extension_registry_sources_config_extension_registry_sources_get"];
        put?: never;
        /** Create Extension Registry Source */
        post: operations["create_extension_registry_source_config_extension_registry_sources_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/extension-registry-sources/{extension_registry_source_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Extension Registry Source */
        get: operations["get_extension_registry_source_config_extension_registry_sources__extension_registry_source_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Extension Registry Source */
        patch: operations["update_extension_registry_source_config_extension_registry_sources__extension_registry_source_id__patch"];
        trace?: never;
    };
    "/config/extension-registry-sources/{extension_registry_source_id}/activate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Activate Extension Registry Source */
        post: operations["activate_extension_registry_source_config_extension_registry_sources__extension_registry_source_id__activate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/extension-registry-sources/{extension_registry_source_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Extension Registry Source Archived State */
        patch: operations["set_extension_registry_source_archived_state_config_extension_registry_sources__extension_registry_source_id__archive_patch"];
        trace?: never;
    };
    "/config/extension-registry-sources/{extension_registry_source_id}/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Sync Extension Registry Source Route */
        post: operations["sync_extension_registry_source_route_config_extension_registry_sources__extension_registry_source_id__sync_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/ingestion-definitions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Ingestion Definitions */
        get: operations["list_ingestion_definitions_config_ingestion_definitions_get"];
        put?: never;
        /** Create Ingestion Definition */
        post: operations["create_ingestion_definition_config_ingestion_definitions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/ingestion-definitions/{ingestion_definition_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Ingestion Definition */
        delete: operations["delete_ingestion_definition_config_ingestion_definitions__ingestion_definition_id__delete"];
        options?: never;
        head?: never;
        /** Update Ingestion Definition */
        patch: operations["update_ingestion_definition_config_ingestion_definitions__ingestion_definition_id__patch"];
        trace?: never;
    };
    "/config/ingestion-definitions/{ingestion_definition_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Ingestion Definition Archived State */
        patch: operations["set_ingestion_definition_archived_state_config_ingestion_definitions__ingestion_definition_id__archive_patch"];
        trace?: never;
    };
    "/config/publication-definitions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Publication Definitions */
        get: operations["list_publication_definitions_config_publication_definitions_get"];
        put?: never;
        /** Create Publication Definition */
        post: operations["create_publication_definition_config_publication_definitions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/publication-definitions/{publication_definition_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Publication Definition */
        patch: operations["update_publication_definition_config_publication_definitions__publication_definition_id__patch"];
        trace?: never;
    };
    "/config/publication-definitions/{publication_definition_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Publication Definition Archived State */
        patch: operations["set_publication_definition_archived_state_config_publication_definitions__publication_definition_id__archive_patch"];
        trace?: never;
    };
    "/config/publication-keys": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Publication Keys */
        get: operations["list_publication_keys_config_publication_keys_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/source-assets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Source Assets */
        get: operations["list_source_assets_config_source_assets_get"];
        put?: never;
        /** Create Source Asset */
        post: operations["create_source_asset_config_source_assets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/source-assets/{source_asset_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Source Asset */
        delete: operations["delete_source_asset_config_source_assets__source_asset_id__delete"];
        options?: never;
        head?: never;
        /** Update Source Asset */
        patch: operations["update_source_asset_config_source_assets__source_asset_id__patch"];
        trace?: never;
    };
    "/config/source-assets/{source_asset_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Source Asset Archived State */
        patch: operations["set_source_asset_archived_state_config_source_assets__source_asset_id__archive_patch"];
        trace?: never;
    };
    "/config/source-systems": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Source Systems */
        get: operations["list_source_systems_config_source_systems_get"];
        put?: never;
        /** Create Source System */
        post: operations["create_source_system_config_source_systems_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/source-systems/{source_system_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Source System */
        patch: operations["update_source_system_config_source_systems__source_system_id__patch"];
        trace?: never;
    };
    "/config/transformation-handlers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Transformation Handlers */
        get: operations["list_transformation_handlers_config_transformation_handlers_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/transformation-packages": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Transformation Packages */
        get: operations["list_transformation_packages_config_transformation_packages_get"];
        put?: never;
        /** Create Transformation Package */
        post: operations["create_transformation_package_config_transformation_packages_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/config/transformation-packages/{transformation_package_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Transformation Package */
        patch: operations["update_transformation_package_config_transformation_packages__transformation_package_id__patch"];
        trace?: never;
    };
    "/config/transformation-packages/{transformation_package_id}/archive": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Set Transformation Package Archived State */
        patch: operations["set_transformation_package_archived_state_config_transformation_packages__transformation_package_id__archive_patch"];
        trace?: never;
    };
    "/contracts/publication-index": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Publication Semantic Index */
        get: operations["list_publication_semantic_index_contracts_publication_index_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/contracts/publication-index/{publication_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Publication Semantic Index Entry */
        get: operations["get_publication_semantic_index_entry_contracts_publication_index__publication_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/contracts/publications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Publication Contracts */
        get: operations["list_publication_contracts_contracts_publications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/contracts/publications/{publication_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Publication Contract */
        get: operations["get_publication_contract_contracts_publications__publication_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/contracts/ui-descriptors": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Ui Descriptors */
        get: operations["list_ui_descriptors_contracts_ui_descriptors_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/auth-audit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Auth Audit */
        get: operations["list_auth_audit_control_auth_audit_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/confidence": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Confidence */
        get: operations["get_confidence_control_confidence_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/confidence/{publication_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Confidence Detail */
        get: operations["get_confidence_detail_control_confidence__publication_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Decisions */
        get: operations["list_decisions_control_decisions_get"];
        put?: never;
        /** Create Decision */
        post: operations["create_decision_control_decisions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/definitions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Decision Definitions */
        get: operations["list_decision_definitions_control_decisions_definitions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/definitions/{decision_key}/subjects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Decision Subject Evidence */
        get: operations["list_decision_subject_evidence_control_decisions_definitions__decision_key__subjects_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/evidence-trace": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Trace Decision Evidence
         * @description Mark decisions whose evidence was corrected since they were recorded.
         */
        post: operations["trace_decision_evidence_control_decisions_evidence_trace_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/outcome-references": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Outcome References */
        get: operations["list_outcome_references_control_decisions_outcome_references_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/reviews": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Decision Reviews
         * @description Commitments whose review is due or required; stopped ones never appear.
         */
        get: operations["list_decision_reviews_control_decisions_reviews_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/{decision_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Decision */
        get: operations["get_decision_control_decisions__decision_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/{decision_id}/follow-ups": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create Decision Follow Up
         * @description Record what was observed. Repeating a request returns the stored follow-up.
         */
        post: operations["create_decision_follow_up_control_decisions__decision_id__follow_ups_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/{decision_id}/outcome-reference": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Outcome Reference */
        get: operations["get_outcome_reference_control_decisions__decision_id__outcome_reference_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/{decision_id}/reopen": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reopen Decision Commitment */
        post: operations["reopen_decision_commitment_control_decisions__decision_id__reopen_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/decisions/{decision_id}/stop": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Stop Decision Commitment */
        post: operations["stop_decision_commitment_control_decisions__decision_id__stop_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/lineage/downstream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Lineage Downstream */
        get: operations["get_lineage_downstream_control_lineage_downstream_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/lineage/upstream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Lineage Upstream */
        get: operations["get_lineage_upstream_control_lineage_upstream_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/operating-horizon": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Operating Horizon
         * @description Read-only seven-day merge of approvals, exports, costs and renewals.
         */
        get: operations["get_operating_horizon_control_operating_horizon_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/operational-summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Operational Summary */
        get: operations["get_operational_summary_control_operational_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/packs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Pack Catalog */
        get: operations["list_pack_catalog_control_packs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/packs/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Pack History */
        get: operations["list_pack_history_control_packs_history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/packs/{pack_key}/actions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Apply Pack Lifecycle Change */
        post: operations["apply_pack_lifecycle_change_control_packs__pack_key__actions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/packs/{pack_key}/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Plan Pack Lifecycle Change */
        post: operations["plan_pack_lifecycle_change_control_packs__pack_key__plan_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/policies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Policies */
        get: operations["list_policies_control_policies_get"];
        put?: never;
        /** Create Policy */
        post: operations["create_policy_control_policies_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/policies/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Preview Policy
         * @description Evaluate a rule document without saving it.
         *
         *     Same validation as create — an invalid document or an unreferenceable
         *     publication is a 422 here too, so the authoring form learns about a
         *     bad rule before it writes one.
         */
        post: operations["preview_policy_control_policies_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/policies/referenceable-publications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Referenceable Publications
         * @description Publications a policy may reference, with their comparable fields.
         *
         *     This is the list an authoring surface must offer. It is narrower than
         *     ``/contracts/publications``, which also advertises current-dimension
         *     contracts that policy evaluation cannot resolve to a relation; a
         *     picker driven off that wider list would offer keys that fail with 422
         *     on save.
         */
        get: operations["list_referenceable_publications_control_policies_referenceable_publications_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/policies/{policy_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Policy */
        get: operations["get_policy_control_policies__policy_id__get"];
        put?: never;
        post?: never;
        /** Delete Policy */
        delete: operations["delete_policy_control_policies__policy_id__delete"];
        options?: never;
        head?: never;
        /** Update Policy */
        patch: operations["update_policy_control_policies__policy_id__patch"];
        trace?: never;
    };
    "/control/publication-audit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Publication Audit */
        get: operations["get_publication_audit_control_publication_audit_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/registry/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Registry Summary */
        get: operations["get_registry_summary_control_registry_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/schedule-dispatches": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Schedule Dispatches */
        get: operations["list_schedule_dispatches_control_schedule_dispatches_get"];
        put?: never;
        /** Create Schedule Dispatch */
        post: operations["create_schedule_dispatch_control_schedule_dispatches_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/schedule-dispatches/{dispatch_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Schedule Dispatch */
        get: operations["get_schedule_dispatch_control_schedule_dispatches__dispatch_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/schedule-dispatches/{dispatch_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Retry Schedule Dispatch */
        post: operations["retry_schedule_dispatch_control_schedule_dispatches__dispatch_id__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/source-freshness": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Source Freshness */
        get: operations["get_source_freshness_control_source_freshness_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/source-lineage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Source Lineage */
        get: operations["get_source_lineage_control_source_lineage_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/terminal/commands": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Terminal Commands */
        get: operations["list_terminal_commands_control_terminal_commands_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/control/terminal/execute": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Execute Terminal Command Endpoint */
        post: operations["execute_terminal_command_endpoint_control_terminal_execute_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/extensions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Extensions */
        get: operations["list_extensions_extensions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/functions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Functions */
        get: operations["list_functions_functions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ingest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Account Transactions */
        post: operations["ingest_account_transactions_ingest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ingest/account-transactions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Account Transactions Alias */
        post: operations["ingest_account_transactions_alias_ingest_account_transactions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ingest/configured-csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Ingest Configured Csv */
        post: operations["ingest_configured_csv_ingest_configured_csv_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ingest/detect-source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Detect Source Upload Target */
        post: operations["detect_source_upload_target_ingest_detect_source_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ingest/dry-run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Dry Run Source Upload */
        post: operations["dry_run_source_upload_ingest_dry_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ingest/ingestion-definitions/{ingestion_definition_id}/process": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Process Ingestion Definition */
        post: operations["process_ingestion_definition_ingest_ingestion_definitions__ingestion_definition_id__process_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/landing/{extension_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Run Landing Extension */
        post: operations["run_landing_extension_landing__extension_key__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/metrics": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Metrics */
        get: operations["metrics_metrics_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/own-accounts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Own Accounts */
        get: operations["list_own_accounts_own_accounts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/own-accounts/questions/{run_id}/{row_number}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Answer Own Account */
        post: operations["answer_own_account_own_accounts_questions__run_id___row_number__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/own-accounts/questions/{run_id}/{row_number}/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Preview Own Account */
        get: operations["preview_own_account_own_accounts_questions__run_id___row_number__preview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/own-accounts/{answer_id}/bring-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Bring Back Answer */
        post: operations["bring_back_answer_own_accounts__answer_id__bring_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/own-accounts/{answer_id}/take-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Take Back Answer */
        post: operations["take_back_answer_own_accounts__answer_id__take_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ready": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Ready */
        get: operations["ready_ready_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/account-balance-trend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Account Balance Trend */
        get: operations["get_account_balance_trend_reports_account_balance_trend_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/affordability-ratios": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Affordability Ratios */
        get: operations["get_affordability_ratios_reports_affordability_ratios_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/almanac/day": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Almanac Day */
        get: operations["get_almanac_day_reports_almanac_day_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/almanac/month": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Almanac Month */
        get: operations["get_almanac_month_reports_almanac_month_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/attention-items": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Attention Items */
        get: operations["get_attention_items_reports_attention_items_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/battery-plan-outcome": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Battery Plan Outcome
         * @description Review-only outcome for the named battery-plan decision.
         *
         *     ``rows`` are verdict rows (one per decision month); ``values`` are the
         *     per-value disclosures. Freshness is that of the assessment;
         *     ``source_checks`` names months whose result was kept, or is not
         *     published yet, because the source could not be read lately;
         *     ``assessments_stopped`` says that no month is assessed any more, because
         *     the profile cannot be used. Estimates are never realized savings and the
         *     response authorizes no action.
         */
        get: operations["get_battery_plan_outcome_reports_battery_plan_outcome_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/budget-envelopes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Budget Envelopes */
        get: operations["get_budget_envelopes_reports_budget_envelopes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/budget-progress": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Budget Progress */
        get: operations["get_budget_progress_reports_budget_progress_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/budget-variance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Budget Variance */
        get: operations["get_budget_variance_reports_budget_variance_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/cashflow-map": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Cashflow Map */
        get: operations["get_cashflow_map_reports_cashflow_map_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/contract-prices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Contract Price Current */
        get: operations["get_contract_price_current_reports_contract_prices_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/contract-renewal-watchlist": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Contract Renewal Watchlist */
        get: operations["get_contract_renewal_watchlist_reports_contract_renewal_watchlist_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/contract-renewal-watchlist/records/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Contract Renewal Watchlist Record */
        get: operations["get_contract_renewal_watchlist_record_reports_contract_renewal_watchlist_records__item_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/contract-review-candidates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Contract Review Candidates */
        get: operations["get_contract_review_candidates_reports_contract_review_candidates_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/contract-review-candidates/records/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Contract Review Candidate Record */
        get: operations["get_contract_review_candidate_record_reports_contract_review_candidates_records__item_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/cost-trend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Cost Trend */
        get: operations["get_cost_trend_reports_cost_trend_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/current-dimensions/{dimension_name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Current Dimension Report */
        get: operations["get_current_dimension_report_reports_current_dimensions__dimension_name__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/domain-cards": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Domain Cards */
        get: operations["get_domain_cards_reports_domain_cards_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/electricity-prices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Electricity Price Current */
        get: operations["get_electricity_price_current_reports_electricity_prices_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/homelab-roi": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Homelab Roi */
        get: operations["get_homelab_roi_reports_homelab_roi_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/household-cost-model": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Household Cost Model */
        get: operations["get_household_cost_model_reports_household_cost_model_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/household-overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Household Overview */
        get: operations["get_household_overview_reports_household_overview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/loan-overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Loan Overview */
        get: operations["get_loan_overview_reports_loan_overview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/loan-schedule/{loan_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Loan Schedule */
        get: operations["get_loan_schedule_reports_loan_schedule__loan_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/loan-variance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Loan Variance */
        get: operations["get_loan_variance_reports_loan_variance_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/monthly-cashflow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Monthly Cashflow */
        get: operations["get_monthly_cashflow_reports_monthly_cashflow_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/monthly-cashflow-by-counterparty": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Monthly Cashflow By Counterparty */
        get: operations["get_monthly_cashflow_by_counterparty_reports_monthly_cashflow_by_counterparty_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/operating-baseline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Operating Baseline */
        get: operations["get_operating_baseline_reports_operating_baseline_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/recent-changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Recent Changes */
        get: operations["get_recent_changes_reports_recent_changes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/recent-large-transactions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Recent Large Transactions */
        get: operations["get_recent_large_transactions_reports_recent_large_transactions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/recurring-cost-baseline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Recurring Cost Baseline */
        get: operations["get_recurring_cost_baseline_reports_recurring_cost_baseline_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/spend-by-category-monthly": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Spend By Category Monthly */
        get: operations["get_spend_by_category_monthly_reports_spend_by_category_monthly_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/spend-heatmap": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Spend Heatmap */
        get: operations["get_spend_heatmap_reports_spend_heatmap_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/subscription-summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Subscription Summary */
        get: operations["get_subscription_summary_reports_subscription_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/transaction-anomalies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Transaction Anomalies */
        get: operations["get_transaction_anomalies_reports_transaction_anomalies_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/transaction-anomalies/records/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Transaction Anomaly Record */
        get: operations["get_transaction_anomaly_record_reports_transaction_anomalies_records__item_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/upcoming-fixed-costs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Upcoming Fixed Costs */
        get: operations["get_upcoming_fixed_costs_reports_upcoming_fixed_costs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/upcoming-fixed-costs/records/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Upcoming Fixed Cost Record */
        get: operations["get_upcoming_fixed_cost_record_reports_upcoming_fixed_costs_records__item_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/usage-vs-price": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Usage Vs Price */
        get: operations["get_usage_vs_price_reports_usage_vs_price_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/utility-cost-summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Utility Cost Summary */
        get: operations["get_utility_cost_summary_reports_utility_cost_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/utility-cost-trend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Utility Cost Trend */
        get: operations["get_utility_cost_trend_reports_utility_cost_trend_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/reports/{extension_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Run Reporting Extension */
        get: operations["run_reporting_extension_reports__extension_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Runs */
        get: operations["list_runs_runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Import Changes */
        get: operations["list_import_changes_runs_changes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/overlaps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Open Overlaps */
        get: operations["list_open_overlaps_runs_overlaps_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/recounts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Recounts
         * @description What an update counts differently, until somebody has seen it.
         */
        get: operations["list_recounts_runs_recounts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/recounts/{recount_id}/seen": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Mark Recount Seen */
        post: operations["mark_recount_seen_runs_recounts__recount_id__seen_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Run */
        get: operations["get_run_runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/bring-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Preview Bring Back */
        get: operations["preview_bring_back_runs__run_id__bring_back_get"];
        put?: never;
        /** Bring Back Import */
        post: operations["bring_back_import_runs__run_id__bring_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/overlap": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Show Overlap */
        get: operations["show_overlap_runs__run_id__overlap_get"];
        put?: never;
        /** Answer Overlap */
        post: operations["answer_overlap_runs__run_id__overlap_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Retry Run */
        post: operations["retry_run_runs__run_id__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/runs/{run_id}/take-back": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Preview Take Back */
        get: operations["preview_take_back_runs__run_id__take_back_get"];
        put?: never;
        /** Take Back Import */
        post: operations["take_back_import_runs__run_id__take_back_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/sources": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Sources */
        get: operations["list_sources_sources_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/transformation-audit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Transformation Audit */
        get: operations["get_transformation_audit_transformation_audit_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/transformations/{extension_key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Run Transformation Extension */
        get: operations["run_transformation_extension_transformations__extension_key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AccountBalanceTrendResponse */
        AccountBalanceTrendResponse: {
            /** Rows */
            rows: components["schemas"]["AccountBalanceTrendRow"][];
        };
        /** AccountBalanceTrendRow */
        AccountBalanceTrendRow: {
            /** Account Id */
            account_id: string;
            /** Booking Month */
            booking_month: string;
            /** Cumulative Balance */
            cumulative_balance: string;
            /** Currency */
            currency: string;
            /** Net Change */
            net_change: string;
            /** Transaction Count */
            transaction_count: number;
        };
        /** AccountPeriods */
        AccountPeriods: {
            /** Name */
            name: string;
            /** Periods */
            periods: components["schemas"]["Period"][];
        };
        /**
         * ActionProposalCreateModel
         * @description A draft. Send the adapter-neutral names; the HA-era aliases still work.
         *
         *     Each pair (``source_policy_id``/``policy_id``,
         *     ``source_policy_name``/``policy_name``, ``delivery_ref``/``notification_id``)
         *     may be given in either spelling; giving both with different values is a
         *     ``422``.
         */
        ActionProposalCreateModel: {
            /** Action Id */
            action_id?: string | null;
            /**
             * Adapter
             * @default platform
             */
            adapter: string;
            /** Created By */
            created_by?: string | null;
            /** Delivery Ref */
            delivery_ref?: string | null;
            /** Idempotency Key */
            idempotency_key?: string | null;
            /** Metadata */
            metadata?: {
                [key: string]: unknown;
            };
            /**
             * Notification Id
             * @deprecated
             * @description Deprecated HA-era alias of delivery_ref; carries the same value.
             */
            notification_id?: string | null;
            /**
             * Policy Id
             * @deprecated
             * @description Deprecated HA-era alias of source_policy_id; carries the same value.
             */
            policy_id?: string | null;
            /**
             * Policy Name
             * @deprecated
             * @description Deprecated HA-era alias of source_policy_name; carries the same value.
             */
            policy_name?: string | null;
            provenance?: components["schemas"]["ProposalProvenanceInputModel"] | null;
            /** Source Key */
            source_key?: string | null;
            /**
             * Source Kind
             * @default agent
             * @enum {string}
             */
            source_kind: "policy" | "assistant" | "operator" | "agent";
            /** Source Policy Id */
            source_policy_id?: string | null;
            /** Source Policy Name */
            source_policy_name?: string | null;
            /** Source Summary */
            source_summary?: string | null;
            /** Value */
            value?: string | null;
            /** Verdict */
            verdict: string;
        };
        /** ActionProposalListModel */
        ActionProposalListModel: {
            /** Proposals */
            proposals: components["schemas"]["ActionProposalModel"][];
        };
        /** ActionProposalModel */
        ActionProposalModel: {
            /** Action Id */
            action_id: string;
            /** Adapter */
            adapter: string;
            /** Approved At */
            approved_at?: string | null;
            /** Created At */
            created_at: string;
            /** Created By */
            created_by?: string | null;
            /**
             * Delivery Ref
             * @description The adapter's delivery handle (the HA approval notification for home_assistant proposals; the action_id otherwise).
             */
            delivery_ref: string;
            /** Dismissed At */
            dismissed_at?: string | null;
            /** History */
            history?: components["schemas"]["ProposalHistoryEventModel"][];
            /** Idempotency Key */
            idempotency_key?: string | null;
            /** Metadata */
            metadata?: {
                [key: string]: unknown;
            };
            /**
             * Notification Id
             * @deprecated
             * @description Deprecated HA-era alias of delivery_ref; carries the same value.
             */
            notification_id: string;
            /**
             * Policy Id
             * @deprecated
             * @description Deprecated HA-era alias of source_policy_id; carries the same value.
             */
            policy_id: string;
            /**
             * Policy Name
             * @deprecated
             * @description Deprecated HA-era alias of source_policy_name; carries the same value.
             */
            policy_name: string;
            provenance?: components["schemas"]["ProposalProvenanceModel"] | null;
            /** Resolution Reason */
            resolution_reason?: string | null;
            /** Resolved By */
            resolved_by?: string | null;
            /** Source Key */
            source_key?: string | null;
            /**
             * Source Kind
             * @default policy
             * @enum {string}
             */
            source_kind: "policy" | "assistant" | "operator" | "agent";
            /**
             * Source Policy Id
             * @description Proposing origin: a policy id, or a tool/agent identity.
             */
            source_policy_id: string;
            /**
             * Source Policy Name
             * @description Human-readable title of the proposal.
             */
            source_policy_name: string;
            /** Source Summary */
            source_summary?: string | null;
            /** Status */
            status: string;
            /** Value */
            value?: string | null;
            /** Verdict */
            verdict: string;
        };
        /** ActionProposalReviewModel */
        ActionProposalReviewModel: {
            /** Change Preview */
            change_preview: components["schemas"]["ProposalChangeRowModel"][];
            effect: components["schemas"]["ProposalEffectModel"];
            /** Evidence */
            evidence: components["schemas"]["ProposalEvidenceModel"][];
            proposal: components["schemas"]["ActionProposalModel"];
            /** Schema Version */
            schema_version: string;
            trust: components["schemas"]["ProposalReviewTrustModel"];
        };
        /** AffordabilityRatiosResponse */
        AffordabilityRatiosResponse: {
            /** As Of */
            as_of?: string | null;
            /**
             * As Of Status
             * @default current
             * @enum {string}
             */
            as_of_status: "current" | "snapshot" | "no_history" | "legacy_denomination_unavailable";
            /** Rows */
            rows: (components["schemas"]["AffordabilityRatiosRow"] | components["schemas"]["AffordabilityRatiosSnapshotRow"])[];
            snapshot?: components["schemas"]["PublicationSnapshotModel"] | null;
        };
        /** AffordabilityRatiosRow */
        AffordabilityRatiosRow: {
            /** Assessment */
            assessment: string;
            /** Currency */
            currency: string;
            /** Denominator */
            denominator: string;
            /** Numerator */
            numerator: string;
            /** Period Label */
            period_label: string;
            /** Ratio */
            ratio: string;
            /** Ratio Name */
            ratio_name: string;
            /** State */
            state: string;
        };
        /** AffordabilityRatiosSnapshotRow */
        AffordabilityRatiosSnapshotRow: {
            /** Assessment */
            assessment: string | null;
            /** Currency */
            currency: string | null;
            /** Denominator */
            denominator: string | null;
            /** Numerator */
            numerator: string | null;
            /** Period Label */
            period_label: string | null;
            /** Ratio */
            ratio: string | null;
            /** Ratio Name */
            ratio_name: string | null;
            /** State */
            state: string | null;
        };
        /** AgentColumnGlossaryModel */
        AgentColumnGlossaryModel: {
            /** Aggregation */
            aggregation?: string | null;
            /** Description */
            description: string;
            /** Grain */
            grain?: string | null;
            /** Json Type */
            json_type: string;
            /** Name */
            name: string;
            /** Nullable */
            nullable: boolean;
            /** Semantic Role */
            semantic_role: string;
            /** Unit */
            unit?: string | null;
        };
        /** AgentPrincipalListModel */
        AgentPrincipalListModel: {
            /** Principals */
            principals: components["schemas"]["AgentPrincipalModel"][];
            /**
             * Registration Authority
             * @default none
             * @constant
             */
            registration_authority: "none";
        };
        /** AgentPrincipalModel */
        AgentPrincipalModel: {
            /** Approved */
            approved: number;
            /** Cited Publications */
            cited_publications?: string[];
            /** Created By */
            created_by: string;
            /** Dismissed */
            dismissed: number;
            /** First Seen At */
            first_seen_at: string;
            /** Last Seen At */
            last_seen_at: string;
            /** Origin */
            origin: string;
            /** Pending */
            pending: number;
            /** Proposal Count */
            proposal_count: number;
            /** Source Kind */
            source_kind: string;
        };
        /** AgentPublicationSampleModel */
        AgentPublicationSampleModel: {
            /** Row Count Bound */
            row_count_bound: number;
            /** Rows */
            rows: {
                [key: string]: unknown;
            }[];
            /** Total Row Count */
            total_row_count?: number | null;
            /** Truncated */
            truncated: boolean;
        };
        /** AgentPublicationTrustModel */
        AgentPublicationTrustModel: {
            /** Assessed At */
            assessed_at?: string | null;
            /** Completeness Pct */
            completeness_pct?: number | null;
            /** Completeness State */
            completeness_state?: string | null;
            /** Confidence Verdict */
            confidence_verdict?: string | null;
            /** Freshness State */
            freshness_state?: string | null;
            /**
             * Guidance
             * @enum {string}
             */
            guidance: "state_as_current" | "state_with_caveat" | "do_not_state_as_current" | "trust_unknown";
            /** Guidance Detail */
            guidance_detail: string;
            /** Publication Key */
            publication_key: string;
            /** Validation State */
            validation_state?: string | null;
        };
        /** AgentSemanticIndexEntryModel */
        AgentSemanticIndexEntryModel: {
            /** Columns */
            columns: components["schemas"]["AgentColumnGlossaryModel"][];
            /** Contract Path */
            contract_path: string;
            /** Display Name */
            display_name: string;
            /** Lineage Path */
            lineage_path: string;
            /** Pack Name */
            pack_name?: string | null;
            /** Pack Version */
            pack_version?: string | null;
            /** Publication Key */
            publication_key: string;
            sample?: components["schemas"]["AgentPublicationSampleModel"] | null;
            /** Schema Name */
            schema_name: string;
            /** Schema Version */
            schema_version: string;
            /** Summary */
            summary: string;
            /** Supported Renderers */
            supported_renderers: string[];
            trust?: components["schemas"]["AgentPublicationTrustModel"] | null;
            /** Ui Descriptor Keys */
            ui_descriptor_keys: string[];
            /** Visibility */
            visibility: string;
        };
        /**
         * AgentSemanticIndexEntryResponseModel
         * @description ``GET /api/agent/semantic-index/{publication_key}``: one publication.
         */
        AgentSemanticIndexEntryResponseModel: {
            /** Generated At */
            generated_at: string;
            publication: components["schemas"]["AgentSemanticIndexEntryModel"];
            /**
             * Schema Version
             * @constant
             */
            schema_version: "1.1.0";
        };
        /**
         * AgentSemanticIndexPageModel
         * @description ``GET /api/agent/semantic-index``: one page of the index.
         */
        AgentSemanticIndexPageModel: {
            /** Generated At */
            generated_at: string;
            /** Next Cursor */
            next_cursor: string | null;
            /** Publications */
            publications: components["schemas"]["AgentSemanticIndexEntryModel"][];
            /**
             * Schema Version
             * @constant
             */
            schema_version: "1.1.0";
            /** Total */
            total: number;
        };
        /** AgentToolCatalogEntryModel */
        AgentToolCatalogEntryModel: {
            /**
             * Access Note
             * @default
             */
            access_note: string;
            /** Annotations */
            annotations: {
                [key: string]: unknown;
            };
            /** Description */
            description: string;
            /**
             * Effect
             * @enum {string}
             */
            effect: "read" | "draft";
            /** Endpoints */
            endpoints: components["schemas"]["AgentToolEndpointModel"][];
            /**
             * Execution Semantics
             * @enum {string}
             */
            execution_semantics: "read" | "write" | "enqueue" | "admin";
            /**
             * Idempotency
             * @enum {string}
             */
            idempotency: "not-allowed" | "optional" | "required";
            /** Input Schema */
            input_schema: {
                [key: string]: unknown;
            };
            /** Name */
            name: string;
            /**
             * Publication Note
             * @default
             */
            publication_note: string;
            /**
             * Publication Scope
             * @enum {string}
             */
            publication_scope: "catalog" | "named" | "cited" | "scenario_engine" | "none";
            /** Publications */
            publications?: string[];
            /** Required Scope */
            required_scope: string;
            /** Title */
            title: string;
            /**
             * Token Reachable
             * @default true
             */
            token_reachable: boolean;
            /** Vuoro Operation */
            vuoro_operation: string;
        };
        /** AgentToolCatalogModel */
        AgentToolCatalogModel: {
            /** Schema Version */
            schema_version: string;
            /** Tools */
            tools: components["schemas"]["AgentToolCatalogEntryModel"][];
        };
        /** AgentToolEndpointModel */
        AgentToolEndpointModel: {
            /** Method */
            method: string;
            /** Path */
            path: string;
        };
        /** AlmanacDayResponse */
        AlmanacDayResponse: {
            /** Count */
            count: number;
            /**
             * Date
             * Format: date
             */
            date: string;
            holiday: components["schemas"]["Holiday"] | null;
            /** Missing */
            missing: components["schemas"]["MissingAccount"][];
            /** Rows */
            rows: components["schemas"]["DayRow"][];
            /**
             * State
             * @enum {string}
             */
            state: "known" | "some" | "none" | "later";
            /**
             * Today
             * Format: date
             */
            today: string;
        };
        /** AlmanacMonthResponse */
        AlmanacMonthResponse: {
            /** Accounts */
            accounts: components["schemas"]["AccountPeriods"][];
            /** Comparison */
            comparison: {
                [key: string]: components["schemas"]["Comparison"];
            };
            /** Currencies */
            currencies: string[];
            /** Days */
            days: components["schemas"]["Day"][];
            /** Month */
            month: string;
            /** Months */
            months: {
                [key: string]: components["schemas"]["MonthTotals"][];
            };
            scales: components["schemas"]["Scales"];
            /**
             * Today
             * Format: date
             */
            today: string;
            /** Totals */
            totals: {
                [key: string]: components["schemas"]["Totals"];
            };
        };
        /** AlmanacUpdatingResponse */
        AlmanacUpdatingResponse: {
            /**
             * Code
             * @constant
             */
            code: "calendar_updating";
            /** Detail */
            detail: string;
        };
        /** AnswerConfidenceSummary */
        AnswerConfidenceSummary: {
            /** Note */
            note?: string | null;
            /** Overall Verdict */
            overall_verdict: string | null;
            /** Stale Source Count */
            stale_source_count: number;
            /** Total Source Count */
            total_source_count: number;
        };
        /** ArchivedStateRequest */
        ArchivedStateRequest: {
            /** Archived */
            archived: boolean;
        };
        /** AssessmentSourceCheckView */
        AssessmentSourceCheckView: {
            /** Checked At */
            checked_at: string;
            /** First Seen At */
            first_seen_at: string;
            /** Kept From Assessed At */
            kept_from_assessed_at: string | null;
            /** Message */
            message: string;
            /** Month */
            month: string;
            /** Reason Codes */
            reason_codes: string[];
            /** Source Not Current Since */
            source_not_current_since: string | null;
            /** State */
            state: string;
        };
        /** AssessmentsStoppedView */
        AssessmentsStoppedView: {
            /** Checked At */
            checked_at: string;
            /** Message */
            message: string;
            /** Reason */
            reason: string;
            /** Since */
            since: string;
        };
        /** AssistantAnswerResponseModel */
        AssistantAnswerResponseModel: {
            /** Answer */
            answer: string;
            answer_confidence?: components["schemas"]["AnswerConfidenceSummary"] | null;
            /** Evidence */
            evidence: {
                [key: string]: {
                    [key: string]: unknown;
                }[];
            };
            /** Follow Up Questions */
            follow_up_questions: string[];
            /** Question */
            question: string;
            /** Requested Domain */
            requested_domain: string;
            /** Resolved Domain */
            resolved_domain: string;
            /** Sources */
            sources: components["schemas"]["AssistantSourceModel"][];
        };
        /** AssistantSourceModel */
        AssistantSourceModel: {
            /** Assessed At */
            assessed_at?: string | null;
            /** Confidence Verdict */
            confidence_verdict?: string | null;
            /** Freshness State */
            freshness_state?: string | null;
            /** Publication Display Name */
            publication_display_name: string;
            /** Publication Index Path */
            publication_index_path: string;
            /** Publication Key */
            publication_key: string;
            /** Rationale */
            rationale: string;
            /** Report Path */
            report_path?: string | null;
            /** Summary */
            summary: string;
        };
        /** AttentionItemRow */
        AttentionItemRow: {
            /** Detail */
            detail: string;
            /** Item Id */
            item_id: string;
            /** Item Type */
            item_type: string;
            /** Severity */
            severity: number;
            /** Source Domain */
            source_domain: string;
            /** Title */
            title: string;
        };
        /** AttentionItemSnapshotRow */
        AttentionItemSnapshotRow: {
            /** Detail */
            detail: string | null;
            /** Item Id */
            item_id: string | null;
            /** Item Type */
            item_type: string | null;
            /** Severity */
            severity: number | null;
            /** Source Domain */
            source_domain: string | null;
            /** Title */
            title: string | null;
        };
        /** AttentionItemsResponse */
        AttentionItemsResponse: {
            /** As Of */
            as_of?: string | null;
            /**
             * As Of Status
             * @default current
             * @enum {string}
             */
            as_of_status: "current" | "snapshot" | "no_history" | "legacy_denomination_unavailable";
            /** Rows */
            rows: (components["schemas"]["AttentionItemRow"] | components["schemas"]["AttentionItemSnapshotRow"])[];
            snapshot?: components["schemas"]["PublicationSnapshotModel"] | null;
        };
        /** BatteryPlanOutcomeResponse */
        BatteryPlanOutcomeResponse: {
            assessments_stopped?: components["schemas"]["AssessmentsStoppedView"] | null;
            /** Decision */
            decision: {
                [key: string]: unknown;
            };
            /** Decision Month */
            decision_month?: string | null;
            /** Publication Keys */
            publication_keys: string[];
            /** Rows */
            rows: components["schemas"]["BatteryPlanOutcomeRow"][];
            /** Source Checks */
            source_checks: components["schemas"]["AssessmentSourceCheckView"][];
            /** Values */
            values: components["schemas"]["BatteryPlanOutcomeValueRow"][];
        };
        /** BatteryPlanOutcomeRow */
        BatteryPlanOutcomeRow: {
            /** Actuation Authorized */
            actuation_authorized: boolean;
            /** Assessed At */
            assessed_at: string;
            /** Assessment Id */
            assessment_id: string;
            /** Backfill Status */
            backfill_status: string;
            /** Claim Basis */
            claim_basis: string;
            /** Complete Window Count */
            complete_window_count: number;
            /** Conflicting Window Count */
            conflicting_window_count: number;
            /** Cost Basis Method */
            cost_basis_method?: string | null;
            /** Coverage Pct */
            coverage_pct?: string | null;
            /** Decision Key */
            decision_key: string;
            /** Decision Month */
            decision_month: string;
            /** Decision Version */
            decision_version: string;
            /** Duplicate Snapshot Count */
            duplicate_snapshot_count: number;
            /** Effective Monthly Cost Eur */
            effective_monthly_cost_eur?: string | null;
            /** Estimated Net Benefit Eur */
            estimated_net_benefit_eur?: string | null;
            /** Estimated Savings Eur */
            estimated_savings_eur?: string | null;
            /** Evidence Status */
            evidence_status: string;
            /** Expected Window Count */
            expected_window_count: number;
            /** Freshness Age Minutes */
            freshness_age_minutes?: string | null;
            /** Freshness Limit Minutes */
            freshness_limit_minutes: number;
            /** Freshness Status */
            freshness_status: string;
            /** Household Timezone */
            household_timezone?: string | null;
            /** Invalid Record Count */
            invalid_record_count: number;
            /** Limitations Json */
            limitations_json: string;
            /** Missing Fields Json */
            missing_fields_json: string;
            /** Missing Window Count */
            missing_window_count: number;
            /** Profile Status */
            profile_status: string;
            /** Reason Codes Json */
            reason_codes_json: string;
            /** Recommendation Scope */
            recommendation_scope: string;
            /** Remediation */
            remediation?: string | null;
            /** Source Calculation Method */
            source_calculation_method?: string | null;
            /** Source Entity Ids Json */
            source_entity_ids_json: string;
            /** Source Evidence Contract Version */
            source_evidence_contract_version?: string | null;
            /** Source Last Period End */
            source_last_period_end?: string | null;
            /** Source Recommendation */
            source_recommendation: string;
            /** Source Report Ingested At */
            source_report_ingested_at?: string | null;
            /** Source Run Ids Json */
            source_run_ids_json: string;
            /** Tariff Snapshot Id */
            tariff_snapshot_id?: string | null;
            /** Tariff Snapshot Json */
            tariff_snapshot_json?: string | null;
            /** Unknown Scope Timestamp Count */
            unknown_scope_timestamp_count: number;
            /** Verdict */
            verdict: string;
        };
        /** BatteryPlanOutcomeValueRow */
        BatteryPlanOutcomeValueRow: {
            /** Assessment Id */
            assessment_id: string;
            /** Decision Month */
            decision_month: string;
            /** Display Order */
            display_order: number;
            /** Is Missing */
            is_missing: boolean;
            /** Note */
            note?: string | null;
            /** Source Reference */
            source_reference?: string | null;
            /** Unit */
            unit?: string | null;
            /** Value Key */
            value_key: string;
            /** Value Label */
            value_label: string;
            /** Value Numeric */
            value_numeric?: string | null;
            /** Value Role */
            value_role: string;
            /** Value Status */
            value_status: string;
            /** Value Text */
            value_text?: string | null;
        };
        /** BriefConfidenceModel */
        BriefConfidenceModel: {
            /** Assessed At */
            assessed_at: string | null;
            /** Completeness Pct */
            completeness_pct: number | null;
            /** Completeness State */
            completeness_state: string;
            /** Freshness State */
            freshness_state: string;
            /** Publication Key */
            publication_key: string | null;
            /** Validation State */
            validation_state: string;
            /** Verdict */
            verdict: string;
        };
        /** BriefCountsModel */
        BriefCountsModel: {
            /** Confirmed */
            confirmed: number;
            /** Critical */
            critical: number;
            /** Info */
            info: number;
            /** Notice */
            notice: number;
            /** Provisional */
            provisional: number;
            /** Warning */
            warning: number;
            /** Withheld */
            withheld: number;
        };
        /** BriefEvidenceRefModel */
        BriefEvidenceRefModel: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "publication" | "run" | "source" | "policy";
            /** Label */
            label: string;
            /** Ref */
            ref: string;
        };
        /** BriefItemModel */
        BriefItemModel: {
            /** Caveats */
            caveats: string[];
            /**
             * Claim Status
             * @enum {string}
             */
            claim_status: "confirmed" | "provisional" | "withheld";
            confidence: components["schemas"]["BriefConfidenceModel"] | null;
            /** Detail */
            detail: string | null;
            /** Evidence */
            evidence: components["schemas"]["BriefEvidenceRefModel"][];
            /** Headline */
            headline: string;
            /** Item Id */
            item_id: string;
            /** Lineage Publication Key */
            lineage_publication_key: string | null;
            /** Remediation */
            remediation: string | null;
            /**
             * Severity
             * @enum {string}
             */
            severity: "info" | "notice" | "warning" | "critical";
        };
        /** BriefSectionModel */
        BriefSectionModel: {
            /** Items */
            items: components["schemas"]["BriefItemModel"][];
            /** Key */
            key: string;
            /** Order */
            order: number;
            /** Publication Keys */
            publication_keys: string[];
            /**
             * Status
             * @enum {string}
             */
            status: "ok" | "attention" | "degraded" | "unavailable";
            /** Summary */
            summary: string;
            /** Title */
            title: string;
        };
        /** BudgetEnvelopeDriftResponse */
        BudgetEnvelopeDriftResponse: {
            /** Rows */
            rows: components["schemas"]["BudgetEnvelopeDriftRow"][];
        };
        /** BudgetEnvelopeDriftRow */
        BudgetEnvelopeDriftRow: {
            /** Actual Amount */
            actual_amount: string;
            /** Budget Name */
            budget_name: string;
            /** Category Id */
            category_id: string;
            /** Currency */
            currency: string;
            /** Drift Amount */
            drift_amount: string;
            /** Drift Pct */
            drift_pct?: string | null;
            /** Drift State */
            drift_state: string;
            /** Envelope Amount */
            envelope_amount: string;
            /** Period Label */
            period_label: string;
            /** State */
            state: string;
        };
        /** BudgetProgressCurrentRow */
        BudgetProgressCurrentRow: {
            /** Budget Name */
            budget_name: string;
            /** Category Id */
            category_id: string;
            /** Currency */
            currency: string;
            /** Remaining */
            remaining: string;
            /** Spent Amount */
            spent_amount: string;
            /** State */
            state: string;
            /** Target Amount */
            target_amount: string;
            /** Utilization Pct */
            utilization_pct: string;
        };
        /** BudgetProgressResponse */
        BudgetProgressResponse: {
            /** Rows */
            rows: components["schemas"]["BudgetProgressCurrentRow"][];
        };
        /** BudgetVarianceResponse */
        BudgetVarianceResponse: {
            /** Rows */
            rows: components["schemas"]["BudgetVarianceRow"][];
        };
        /** BudgetVarianceRow */
        BudgetVarianceRow: {
            /** Actual Amount */
            actual_amount: string;
            /** Budget Name */
            budget_name: string;
            /** Category Id */
            category_id: string;
            /** Currency */
            currency: string;
            /** Period Label */
            period_label: string;
            /** State */
            state: string;
            /** Status */
            status: string;
            /** Target Amount */
            target_amount: string;
            /** Variance */
            variance: string;
            /** Variance Pct */
            variance_pct?: string | null;
        };
        /** CashflowMapDisclosure */
        CashflowMapDisclosure: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Severity */
            severity: string;
        };
        /** CashflowMapLink */
        CashflowMapLink: {
            /** Amount */
            amount: string;
            /** Source */
            source: string;
            /** Target */
            target: string;
        };
        /** CashflowMapNode */
        CashflowMapNode: {
            /** Amount */
            amount: string;
            /** Column */
            column: number;
            /** Id */
            id: string;
            /** Kind */
            kind: string;
            /** Label */
            label: string;
            /** Members */
            members: string[];
            /** Share */
            share: number;
            /** Transaction Count */
            transaction_count: number;
            /** Trend */
            trend: components["schemas"]["CashflowMapTrendPoint"][];
        };
        /** CashflowMapProvenance */
        CashflowMapProvenance: {
            /** Data Through */
            data_through: string | null;
            /** Publications */
            publications: string[];
            /** Transaction Count */
            transaction_count: number;
        };
        /** CashflowMapResponse */
        CashflowMapResponse: {
            /** Currency */
            currency: string | null;
            /** Disclosures */
            disclosures: components["schemas"]["CashflowMapDisclosure"][];
            /** Grouping */
            grouping: string;
            /** Include Transfers */
            include_transfers: boolean;
            /** Links */
            links: components["schemas"]["CashflowMapLink"][];
            /** Month */
            month: string | null;
            /** Months Available */
            months_available: string[];
            /** Next Month */
            next_month: string | null;
            /** Nodes */
            nodes: components["schemas"]["CashflowMapNode"][];
            /** Previous Month */
            previous_month: string | null;
            provenance: components["schemas"]["CashflowMapProvenance"];
            totals: components["schemas"]["CashflowMapTotals"];
            /** Transfers */
            transfers: components["schemas"]["CashflowMapTransfer"][];
        };
        /** CashflowMapTotals */
        CashflowMapTotals: {
            /** Drawn From Savings */
            drawn_from_savings: string;
            /** Expense */
            expense: string;
            /** Income */
            income: string;
            /** Kept */
            kept: string;
            /** Mapped Expense */
            mapped_expense: string;
            /** Mapped Income */
            mapped_income: string;
            /** Net */
            net: string;
            /** Transfers */
            transfers: string;
            /** Transfers In */
            transfers_in: string;
            /** Transfers Out */
            transfers_out: string;
        };
        /** CashflowMapTransfer */
        CashflowMapTransfer: {
            /** Amount */
            amount: string;
            /** Expense Account */
            expense_account: string | null;
            /** Expense Booked At */
            expense_booked_at: string | null;
            /** Income Account */
            income_account: string | null;
            /** Income Booked At */
            income_booked_at: string | null;
            /** Link Kind */
            link_kind?: string | null;
        };
        /** CashflowMapTrendPoint */
        CashflowMapTrendPoint: {
            /** Amount */
            amount: string;
            /** Month */
            month: string;
        };
        /** CategoryDeleteResponse */
        CategoryDeleteResponse: {
            /** Rule Id */
            rule_id: string;
            /** Status */
            status: string;
        };
        /** CategoryOverrideDeleteResponse */
        CategoryOverrideDeleteResponse: {
            /** Counterparty Name */
            counterparty_name: string;
            /** Status */
            status: string;
        };
        /** CategoryOverrideRow */
        CategoryOverrideRow: {
            /** Category */
            category: string;
            /** Counterparty Name */
            counterparty_name?: string | null;
        };
        /** CategoryOverridesResponse */
        CategoryOverridesResponse: {
            /** Rows */
            rows: components["schemas"]["CategoryOverrideRow"][];
        };
        /** CategoryRuleRow */
        CategoryRuleRow: {
            /** Category */
            category: string;
            /** Pattern */
            pattern: string;
            /** Priority */
            priority: number;
            /** Rule Id */
            rule_id?: string | null;
        };
        /** CategoryRulesResponse */
        CategoryRulesResponse: {
            /** Rows */
            rows: components["schemas"]["CategoryRuleRow"][];
        };
        /** ColumnMappingPreviewRequest */
        ColumnMappingPreviewRequest: {
            /** Column Mapping Id */
            column_mapping_id: string;
            /** Dataset Contract Id */
            dataset_contract_id: string;
            /**
             * Preview Limit
             * @default 5
             */
            preview_limit: number;
            /** Sample Csv */
            sample_csv: string;
        };
        /** ColumnMappingRequest */
        ColumnMappingRequest: {
            /** Column Mapping Id */
            column_mapping_id: string;
            /** Dataset Contract Id */
            dataset_contract_id: string;
            /** Rules */
            rules: components["schemas"]["ColumnMappingRuleRequest"][];
            /** Source System Id */
            source_system_id: string;
            /** Version */
            version: number;
        };
        /** ColumnMappingRuleRequest */
        ColumnMappingRuleRequest: {
            /** Default Value */
            default_value?: string | null;
            /** Function Key */
            function_key?: string | null;
            /** Source Column */
            source_column?: string | null;
            /** Target Column */
            target_column: string;
        };
        /**
         * ColumnType
         * @enum {string}
         */
        ColumnType: "string" | "integer" | "decimal" | "date" | "datetime" | "boolean";
        /** CommitmentReopenRequest */
        CommitmentReopenRequest: {
            /** Reason */
            reason: string;
        };
        /** CommitmentStopRequest */
        CommitmentStopRequest: {
            /** Reason */
            reason: string;
            /** Stop Condition Key */
            stop_condition_key: string;
        };
        /** Comparison */
        Comparison: {
            /** Accounts */
            accounts: string[];
            /** All Accounts */
            all_accounts: boolean;
            /** Out */
            out: string;
            /** Previous Out */
            previous_out: string;
            /**
             * Previous To
             * Format: date
             */
            previous_to: string;
            /**
             * To
             * Format: date
             */
            to: string;
        };
        /** ConfiguredIngestionProcessResponseModel */
        ConfiguredIngestionProcessResponseModel: {
            /** Promotions */
            promotions?: components["schemas"]["PromotionResultModel"][] | null;
            result: components["schemas"]["ConfiguredIngestionProcessResultModel"];
        };
        /** ConfiguredIngestionProcessResultModel */
        ConfiguredIngestionProcessResultModel: {
            /** Discovered Files */
            discovered_files: number;
            /** Ingestion Definition Id */
            ingestion_definition_id: string;
            /** Processed Files */
            processed_files: number;
            /** Rejected Files */
            rejected_files: number;
            /** Run Ids */
            run_ids: string[];
        };
        /** ContractPriceCurrentResponse */
        ContractPriceCurrentResponse: {
            /** Contract Type */
            contract_type?: string | null;
            /** Rows */
            rows: components["schemas"]["ContractPriceCurrentRow"][];
            /** Status */
            status?: string | null;
        };
        /** ContractPriceCurrentRow */
        ContractPriceCurrentRow: {
            /** Billing Cycle */
            billing_cycle: string;
            /** Contract Id */
            contract_id: string;
            /** Contract Name */
            contract_name: string;
            /** Contract Type */
            contract_type: string;
            /** Currency */
            currency: string;
            /** Price Component */
            price_component: string;
            /** Provider */
            provider: string;
            /** Quantity Unit */
            quantity_unit?: string | null;
            /** Status */
            status: string;
            /** Unit Price */
            unit_price: string;
            /** Valid From */
            valid_from: string;
            /** Valid To */
            valid_to?: string | null;
        };
        /** ContractRenewalWatchlistRecordResponse */
        ContractRenewalWatchlistRecordResponse: {
            /** Item Id */
            item_id: string;
            /** Rows */
            rows: components["schemas"]["ContractRenewalWatchlistRow"][];
        };
        /** ContractRenewalWatchlistResponse */
        ContractRenewalWatchlistResponse: {
            /** Rows */
            rows: components["schemas"]["ContractRenewalWatchlistRow"][];
        };
        /** ContractRenewalWatchlistRow */
        ContractRenewalWatchlistRow: {
            /** Contract Duration Days */
            contract_duration_days?: number | null;
            /** Contract Id */
            contract_id: string;
            /** Contract Name */
            contract_name: string;
            /** Currency */
            currency: string;
            /** Current Price */
            current_price: string;
            /** Days Until Renewal */
            days_until_renewal: number;
            /** Provider */
            provider: string;
            /** Renewal Date */
            renewal_date: string;
            /** Utility Type */
            utility_type: string;
        };
        /** ContractReviewCandidatesRecordResponse */
        ContractReviewCandidatesRecordResponse: {
            /** Item Id */
            item_id: string;
            /** Rows */
            rows: components["schemas"]["ContractReviewCandidatesRow"][];
        };
        /** ContractReviewCandidatesResponse */
        ContractReviewCandidatesResponse: {
            /** Rows */
            rows: components["schemas"]["ContractReviewCandidatesRow"][];
        };
        /** ContractReviewCandidatesRow */
        ContractReviewCandidatesRow: {
            /** Contract Id */
            contract_id: string;
            /** Currency */
            currency: string;
            /** Current Price */
            current_price: string;
            /** Market Reference */
            market_reference?: string | null;
            /** Provider */
            provider: string;
            /** Reason */
            reason: string;
            /** Score */
            score: number;
            /** Utility Type */
            utility_type: string;
        };
        /** CostTrend12MRow */
        CostTrend12MRow: {
            /** Amount */
            amount: string;
            /** Change Pct */
            change_pct?: string | null;
            /** Cost Type */
            cost_type: string;
            /** Currency */
            currency: string;
            /** Period Label */
            period_label: string;
            /** Prev Amount */
            prev_amount?: string | null;
        };
        /** CostTrendResponse */
        CostTrendResponse: {
            /** Rows */
            rows: components["schemas"]["CostTrend12MRow"][];
        };
        /** CreateCategoryRequest */
        CreateCategoryRequest: {
            /** Category Id */
            category_id: string;
            /** Display Name */
            display_name: string;
            /**
             * Domain
             * @default finance
             */
            domain: string;
            /**
             * Is Budget Eligible
             * @default true
             */
            is_budget_eligible: boolean;
            /** Parent Id */
            parent_id?: string | null;
        };
        /** CurrentDimensionResponse */
        CurrentDimensionResponse: {
            /** Dimension */
            dimension: string;
            /** Rows */
            rows: (components["schemas"]["DimAccountRow"] | components["schemas"]["DimCounterpartyRow"] | components["schemas"]["DimContractRow"] | components["schemas"]["DimCategoryRow"] | components["schemas"]["DimMeterRow"] | components["schemas"]["DimBudgetRow"] | components["schemas"]["DimLoanRow"] | components["schemas"]["DimAssetRow"] | components["schemas"]["DimEntityRow"] | components["schemas"]["DimHouseholdMemberRow"] | components["schemas"]["DimNodeRow"] | components["schemas"]["DimDeviceRow"] | components["schemas"]["DimServiceRow"] | components["schemas"]["DimWorkloadRow"])[];
        };
        /** CurrentOperatingBaselineRow */
        CurrentOperatingBaselineRow: {
            /** Baseline Type */
            baseline_type: string;
            /** Currency */
            currency: string;
            /** Description */
            description: string;
            /** Period Label */
            period_label: string;
            /** Value */
            value: string;
        };
        /** DatasetColumnRequest */
        DatasetColumnRequest: {
            /** Name */
            name: string;
            /**
             * Required
             * @default true
             */
            required: boolean;
            type: components["schemas"]["ColumnType"];
        };
        /** DatasetContractRequest */
        DatasetContractRequest: {
            /** Allow Extra Columns */
            allow_extra_columns: boolean;
            /** Columns */
            columns: components["schemas"]["DatasetColumnRequest"][];
            /** Dataset Contract Id */
            dataset_contract_id: string;
            /** Dataset Name */
            dataset_name: string;
            /** Version */
            version: number;
        };
        /** Day */
        Day: {
            /**
             * Date
             * Format: date
             */
            date: string;
            /**
             * Figures
             * @description Per currency; only currencies with rows. Read with the state.
             */
            figures: {
                [key: string]: components["schemas"]["DayFigures"];
            };
            holiday: components["schemas"]["Holiday"] | null;
            /** Missing */
            missing: components["schemas"]["MissingAccount"][];
            /**
             * State
             * @enum {string}
             */
            state: "known" | "some" | "none" | "later";
        };
        /** DayFigures */
        DayFigures: {
            /** In */
            in: string;
            /**
             * Moves
             * @description Rows moved between own accounts.
             */
            moves: number;
            /** Moves In */
            moves_in: string;
            /** Moves Out */
            moves_out: string;
            /** Out */
            out: string;
            /** Rows */
            rows: number;
        };
        /** DayRow */
        DayRow: {
            /** Account */
            account: string;
            /** Amount */
            amount: string;
            /** Category */
            category: string | null;
            /** Currency */
            currency: string;
            /** Own Move */
            own_move: boolean;
            /** Payee */
            payee: string;
        };
        /** DecisionCreateRequest */
        DecisionCreateRequest: {
            /**
             * Decided At
             * @description Retrospective entry: when the household actually decided, if earlier than now. The observation window derives from it; requires retrospective_basis.
             */
            decided_at?: string | null;
            /** Decision Key */
            decision_key: string;
            /** Evidence Gaps Acknowledged */
            evidence_gaps_acknowledged?: string[];
            /**
             * Follow Up Due On
             * @description Optional review date; may not fall before the observation window closes.
             */
            follow_up_due_on?: string | null;
            /** Outcome */
            outcome: string;
            /** Rationale */
            rationale: string;
            /**
             * Retrospective Basis
             * @description What shows the decision was made then (contract date, bill, note).
             */
            retrospective_basis?: string | null;
            /**
             * Subject Period
             * @description Subject period of the decision (see the definition's subject_period_label).
             */
            subject_period: string;
            /**
             * Subject Row Ref
             * @description Row reference (assessment_id) the decision-maker reviewed; refused if stale.
             */
            subject_row_ref?: string | null;
            /** Uncertainty */
            uncertainty?: string | null;
            /**
             * Work Ref
             * @description Your own reference to the work this decision belongs to, such as an issue. It is exported as given; HLA never fills it in.
             */
            work_ref?: string | null;
        };
        /** DecisionFollowUpCreateRequest */
        DecisionFollowUpCreateRequest: {
            /**
             * Attention Minutes
             * @description Operator minutes spent on this review; omit when unknown (never zero). On a correction: the corrected total, or omit to keep the earlier figure.
             */
            attention_minutes?: number | null;
            /** Attribution Hypothesis */
            attribution_hypothesis?: string | null;
            /** Attribution Uncertainty */
            attribution_uncertainty?: string | null;
            /**
             * Baseline Value Key
             * @description Compare with this value pinned in the decision's commitment baseline.
             */
            baseline_value_key?: string | null;
            /** Confounders */
            confounders?: string[];
            /**
             * Corrects Follow Up Id
             * @description The follow-up of this decision that this one corrects; both stay readable.
             */
            corrects_follow_up_id?: string | null;
            /** Estimated Baseline Basis */
            estimated_baseline_basis?: string | null;
            /**
             * Estimated Baseline Eur
             * @description Explicit estimate to compare with; requires estimated_baseline_basis.
             */
            estimated_baseline_eur?: number | string | null;
            /** Evidence Effect */
            evidence_effect: string;
            /** Missing Evidence */
            missing_evidence?: string[];
            /** Notes */
            notes?: string | null;
            /** Observation Period */
            observation_period?: string | null;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Realized Result */
            realized_result: string;
            /** Realized Value Eur */
            realized_value_eur?: number | string | null;
            /** Realized Value Status */
            realized_value_status?: string | null;
        };
        /** DimAccountRow */
        DimAccountRow: {
            /** Account Id */
            account_id: string;
            /** Currency */
            currency?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimAssetRow */
        DimAssetRow: {
            /** Asset Id */
            asset_id: string;
            /** Asset Name */
            asset_name?: string | null;
            /** Asset Type */
            asset_type?: string | null;
            /** Currency */
            currency?: string | null;
            /** Location */
            location?: string | null;
            /** Purchase Date */
            purchase_date?: string | null;
            /** Purchase Price */
            purchase_price?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimBudgetRow */
        DimBudgetRow: {
            /** Budget Id */
            budget_id: string;
            /** Budget Name */
            budget_name?: string | null;
            /** Category Id */
            category_id?: string | null;
            /** Currency */
            currency?: string | null;
            /** Period Type */
            period_type?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimCategoryRow */
        DimCategoryRow: {
            /** Category Id */
            category_id: string;
            /** Display Name */
            display_name?: string | null;
            /** Domain */
            domain?: string | null;
            /** Is Budget Eligible */
            is_budget_eligible?: boolean | null;
            /** Is System */
            is_system?: boolean | null;
            /** Parent Id */
            parent_id?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimContractRow */
        DimContractRow: {
            /** Contract Id */
            contract_id: string;
            /** Contract Name */
            contract_name?: string | null;
            /** Contract Type */
            contract_type?: string | null;
            /** Currency */
            currency?: string | null;
            /** End Date */
            end_date?: string | null;
            /** Provider */
            provider?: string | null;
            /** Sk */
            sk: string;
            /** Start Date */
            start_date?: string | null;
        };
        /** DimCounterpartyRow */
        DimCounterpartyRow: {
            /** Category */
            category?: string | null;
            /** Category Id */
            category_id?: string | null;
            /** Counterparty Name */
            counterparty_name: string;
            /** Sk */
            sk: string;
        };
        /** DimDeviceRow */
        DimDeviceRow: {
            /** Device Id */
            device_id: string;
            /** Device Name */
            device_name?: string | null;
            /** Device Type */
            device_type?: string | null;
            /** Location */
            location?: string | null;
            /** Power Rating Watts */
            power_rating_watts?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimEntityRow */
        DimEntityRow: {
            /** Area */
            area?: string | null;
            /** Device Name */
            device_name?: string | null;
            /** Entity Class */
            entity_class?: string | null;
            /** Entity Domain */
            entity_domain?: string | null;
            /** Entity Id */
            entity_id: string;
            /** Entity Name */
            entity_name?: string | null;
            /** Integration */
            integration?: string | null;
            /** Sk */
            sk: string;
            /** Unit */
            unit?: string | null;
        };
        /** DimHouseholdMemberRow */
        DimHouseholdMemberRow: {
            /** Active */
            active?: boolean | null;
            /** Display Name */
            display_name?: string | null;
            /** Member Id */
            member_id: string;
            /** Role */
            role?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimLoanRow */
        DimLoanRow: {
            /** Annual Rate */
            annual_rate?: string | null;
            /** Currency */
            currency?: string | null;
            /** Lender */
            lender?: string | null;
            /** Loan Id */
            loan_id: string;
            /** Loan Name */
            loan_name?: string | null;
            /** Loan Type */
            loan_type?: string | null;
            /** Payment Frequency */
            payment_frequency?: string | null;
            /** Principal */
            principal?: string | null;
            /** Sk */
            sk: string;
            /** Start Date */
            start_date?: string | null;
            /** Term Months */
            term_months?: number | null;
        };
        /** DimMeterRow */
        DimMeterRow: {
            /** Default Unit */
            default_unit?: string | null;
            /** Location */
            location?: string | null;
            /** Meter Id */
            meter_id: string;
            /** Meter Name */
            meter_name?: string | null;
            /** Sk */
            sk: string;
            /** Utility Type */
            utility_type?: string | null;
        };
        /** DimNodeRow */
        DimNodeRow: {
            /** Cpu */
            cpu?: string | null;
            /** Hostname */
            hostname: string;
            /** Node Name */
            node_name?: string | null;
            /** Os */
            os?: string | null;
            /** Ram Gb */
            ram_gb?: string | null;
            /** Role */
            role?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimServiceRow */
        DimServiceRow: {
            /** Criticality */
            criticality?: string | null;
            /** Host */
            host?: string | null;
            /** Managed By */
            managed_by?: string | null;
            /** Service Id */
            service_id: string;
            /** Service Name */
            service_name?: string | null;
            /** Service Type */
            service_type?: string | null;
            /** Sk */
            sk: string;
        };
        /** DimWorkloadRow */
        DimWorkloadRow: {
            /** Display Name */
            display_name?: string | null;
            /** Entity Id */
            entity_id?: string | null;
            /** Host */
            host?: string | null;
            /** Sk */
            sk: string;
            /** Workload Id */
            workload_id: string;
            /** Workload Type */
            workload_type?: string | null;
        };
        /** DomainAttention */
        DomainAttention: {
            /** Href */
            href: string;
            /** Key */
            key: string;
            /** Label */
            label: string;
            /** Priority */
            priority: number | null;
        };
        /** DomainCard */
        DomainCard: {
            attention?: components["schemas"]["DomainAttention"] | null;
            /**
             * Attention State
             * @default unavailable
             * @enum {string}
             */
            attention_state: "available" | "empty" | "unavailable";
            /**
             * Domain Key
             * @enum {string}
             */
            domain_key: "finance" | "utilities" | "homelab";
            /** Headline */
            headline?: components["schemas"]["DomainPoint"][];
            /**
             * Metric State
             * @default unavailable
             * @enum {string}
             */
            metric_state: "available" | "empty" | "unavailable";
            /** Trend */
            trend?: components["schemas"]["DomainPoint"][];
            /**
             * Trend State
             * @default unavailable
             * @enum {string}
             */
            trend_state: "available" | "insufficient_history" | "unavailable";
        };
        /** DomainCardsResponse */
        DomainCardsResponse: {
            /** Cards */
            cards: components["schemas"]["DomainCard"][];
        };
        /** DomainPoint */
        DomainPoint: {
            /** Known Count */
            known_count?: number | null;
            /** Period */
            period: string;
            /** Run Id */
            run_id?: string | null;
            /** Unit */
            unit: string;
            /** Value */
            value: string | number;
        };
        /** ElectricityPriceCurrentResponse */
        ElectricityPriceCurrentResponse: {
            /** Rows */
            rows: components["schemas"]["ElectricityPriceCurrentRow"][];
        };
        /** ElectricityPriceCurrentRow */
        ElectricityPriceCurrentRow: {
            /** Billing Cycle */
            billing_cycle: string;
            /** Contract Id */
            contract_id: string;
            /** Contract Name */
            contract_name: string;
            /** Contract Type */
            contract_type: string;
            /** Currency */
            currency: string;
            /** Price Component */
            price_component: string;
            /** Provider */
            provider: string;
            /** Quantity Unit */
            quantity_unit?: string | null;
            /** Status */
            status: string;
            /** Unit Price */
            unit_price: string;
            /** Valid From */
            valid_from: string;
            /** Valid To */
            valid_to?: string | null;
        };
        /** EvidenceTraceRequest */
        EvidenceTraceRequest: {
            /** Decision Key */
            decision_key?: string | null;
        };
        /** ExecutionScheduleRequest */
        ExecutionScheduleRequest: {
            /** Cron Expression */
            cron_expression: string;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /**
             * Max Concurrency
             * @default 1
             */
            max_concurrency: number;
            /** Schedule Id */
            schedule_id: string;
            /** Target Kind */
            target_kind: string;
            /** Target Ref */
            target_ref: string;
            /**
             * Timezone
             * @default UTC
             */
            timezone: string;
        };
        /** ExpenseShockRequest */
        ExpenseShockRequest: {
            /** Expense Pct Delta */
            expense_pct_delta: string;
            /** Label */
            label?: string | null;
            /** Projection Months */
            projection_months?: number | null;
        };
        /** ExtensionRegistryActivationRequest */
        ExtensionRegistryActivationRequest: {
            /** Extension Registry Revision Id */
            extension_registry_revision_id: string;
        };
        /** ExtensionRegistrySourceRequest */
        ExtensionRegistrySourceRequest: {
            /** Auth Secret Key */
            auth_secret_key?: string | null;
            /** Auth Secret Name */
            auth_secret_name?: string | null;
            /** Desired Ref */
            desired_ref?: string | null;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Extension Registry Source Id */
            extension_registry_source_id: string;
            /** Location */
            location: string;
            /** Name */
            name: string;
            /** Source Kind */
            source_kind: string;
            /** Subdirectory */
            subdirectory?: string | null;
        };
        /** ExtensionRegistrySyncRequest */
        ExtensionRegistrySyncRequest: {
            /**
             * Activate
             * @default false
             */
            activate: boolean;
        };
        /** ExtensionReportResponse */
        ExtensionReportResponse: {
            /** Result */
            result: unknown;
        };
        /**
         * FileOutcomeModel
         * @description What a loan, budget, subscription or price file did, row by row.
         */
        FileOutcomeModel: {
            /** Changed */
            changed: number;
            /**
             * Counts Nothing
             * @default false
             */
            counts_nothing: boolean;
            /** Messages */
            messages: string[];
            /** New */
            new: number;
            /** Same */
            same: number;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** HaActionsStatusModel */
        HaActionsStatusModel: {
            /** Action Log Size */
            action_log_size: number;
            /**
             * Approval Approved Count
             * @default 0
             */
            approval_approved_count: number;
            /**
             * Approval Dismissed Count
             * @default 0
             */
            approval_dismissed_count: number;
            /**
             * Approval Pending Count
             * @default 0
             */
            approval_pending_count: number;
            /**
             * Approval Tracked Count
             * @default 0
             */
            approval_tracked_count: number;
            /** Connected */
            connected: boolean;
            /** Dispatch Count */
            dispatch_count: number;
            /** Enabled */
            enabled: boolean;
            /** Error Count */
            error_count: number;
            /** Last Dispatch At */
            last_dispatch_at?: string | null;
            /** Tracked Policies */
            tracked_policies: number;
        };
        /** HaApprovalProposalCreateModel */
        HaApprovalProposalCreateModel: {
            /** Action Id */
            action_id?: string | null;
            /** Created By */
            created_by?: string | null;
            /** Metadata */
            metadata?: {
                [key: string]: unknown;
            };
            /** Notification Id */
            notification_id?: string | null;
            /** Policy Id */
            policy_id: string;
            /** Policy Name */
            policy_name: string;
            /** Source Key */
            source_key?: string | null;
            /**
             * Source Kind
             * @default assistant
             * @enum {string}
             */
            source_kind: "policy" | "assistant" | "operator";
            /** Source Summary */
            source_summary?: string | null;
            /** Value */
            value?: string | null;
            /** Verdict */
            verdict: string;
        };
        /** HaApprovalProposalListModel */
        HaApprovalProposalListModel: {
            /** Proposals */
            proposals: components["schemas"]["HaApprovalProposalModel"][];
        };
        /** HaApprovalProposalModel */
        HaApprovalProposalModel: {
            /** Action Id */
            action_id: string;
            /**
             * Adapter
             * @default home_assistant
             */
            adapter: string;
            /** Approved At */
            approved_at?: string | null;
            /** Created At */
            created_at: string;
            /** Created By */
            created_by?: string | null;
            /** Dismissed At */
            dismissed_at?: string | null;
            /** Metadata */
            metadata?: {
                [key: string]: unknown;
            };
            /** Notification Id */
            notification_id: string;
            /** Policy Id */
            policy_id: string;
            /** Policy Name */
            policy_name: string;
            /** Source Key */
            source_key?: string | null;
            /**
             * Source Kind
             * @default policy
             * @enum {string}
             */
            source_kind: "policy" | "assistant" | "operator" | "agent";
            /** Source Summary */
            source_summary?: string | null;
            /** Status */
            status: string;
            /** Value */
            value?: string | null;
            /** Verdict */
            verdict: string;
        };
        /** HaBridgeAreaRegistryRecord */
        HaBridgeAreaRegistryRecord: {
            /** Area Id */
            area_id: string;
            /** Floor Id */
            floor_id?: string | null;
            /** Name */
            name: string;
        };
        /** HaBridgeDeviceRegistryRecord */
        HaBridgeDeviceRegistryRecord: {
            /** Area Id */
            area_id?: string | null;
            /** Device Id */
            device_id: string;
            /** Entry Type */
            entry_type?: string | null;
            /** Integration */
            integration?: string | null;
            /** Manufacturer */
            manufacturer?: string | null;
            /** Model */
            model?: string | null;
            /** Name */
            name?: string | null;
        };
        /** HaBridgeEntityRegistryRecord */
        HaBridgeEntityRegistryRecord: {
            /** Area Id */
            area_id?: string | null;
            /** Device Class */
            device_class?: string | null;
            /** Device Id */
            device_id?: string | null;
            /** Disabled By */
            disabled_by?: string | null;
            /** Domain */
            domain?: string | null;
            /** Entity Id */
            entity_id: string;
            /** Entity Registry Id */
            entity_registry_id: string;
            /** Labels */
            labels?: string[];
            /** Platform */
            platform?: string | null;
            /** State Class */
            state_class?: string | null;
            /** Unique Id */
            unique_id?: string | null;
            /** Unit Of Measurement */
            unit_of_measurement?: string | null;
        };
        /** HaBridgeEventRecord */
        HaBridgeEventRecord: {
            /** Attributes */
            attributes?: {
                [key: string]: unknown;
            };
            /** Entity Id */
            entity_id: string;
            /** Entity Registry Id */
            entity_registry_id: string;
            /**
             * Event Fired At
             * Format: date-time
             */
            event_fired_at: string;
            /**
             * Event Type
             * @default state_changed
             */
            event_type: string;
            /** Last Changed */
            last_changed?: string | null;
            /** Last Updated */
            last_updated?: string | null;
            /** Old State */
            old_state?: string | null;
            /** State */
            state: string;
        };
        /** HaBridgeEventsPayload */
        HaBridgeEventsPayload: {
            /** Bridge Instance Id */
            bridge_instance_id: string;
            /**
             * Captured At
             * Format: date-time
             */
            captured_at: string;
            /** Events */
            events?: components["schemas"]["HaBridgeEventRecord"][];
            /**
             * Schema Version
             * @default 1.0
             */
            schema_version: string;
        };
        /** HaBridgeHeartbeatPayload */
        HaBridgeHeartbeatPayload: {
            /** Bridge Instance Id */
            bridge_instance_id: string;
            /** Bridge Version */
            bridge_version?: string | null;
            /**
             * Buffering
             * @default false
             */
            buffering: boolean;
            /** Connected */
            connected: boolean;
            /**
             * Entity Count
             * @default 0
             */
            entity_count: number;
            /** Ha Version */
            ha_version?: string | null;
            /** Last Delivery At */
            last_delivery_at?: string | null;
            /**
             * Observed At
             * Format: date-time
             */
            observed_at: string;
            /** Oldest Queued At */
            oldest_queued_at?: string | null;
            /**
             * Queued Events
             * @default 0
             */
            queued_events: number;
            /**
             * Schema Version
             * @default 1.0
             */
            schema_version: string;
        };
        /** HaBridgeRegistryPayload */
        HaBridgeRegistryPayload: {
            /** Areas */
            areas?: components["schemas"]["HaBridgeAreaRegistryRecord"][];
            /** Bridge Instance Id */
            bridge_instance_id: string;
            /**
             * Captured At
             * Format: date-time
             */
            captured_at: string;
            /** Devices */
            devices?: components["schemas"]["HaBridgeDeviceRegistryRecord"][];
            /** Entities */
            entities?: components["schemas"]["HaBridgeEntityRegistryRecord"][];
            /**
             * Schema Version
             * @default 1.0
             */
            schema_version: string;
        };
        /** HaBridgeStateRecord */
        HaBridgeStateRecord: {
            /** Attributes */
            attributes?: {
                [key: string]: unknown;
            };
            /** Entity Id */
            entity_id: string;
            /** Entity Registry Id */
            entity_registry_id: string;
            /** Last Changed */
            last_changed?: string | null;
            /** Last Updated */
            last_updated?: string | null;
            /** State */
            state: string;
        };
        /** HaBridgeStatesPayload */
        HaBridgeStatesPayload: {
            /**
             * Batch Source
             * @default snapshot
             */
            batch_source: string;
            /** Bridge Instance Id */
            bridge_instance_id: string;
            /**
             * Captured At
             * Format: date-time
             */
            captured_at: string;
            /**
             * Schema Version
             * @default 1.0
             */
            schema_version: string;
            /** States */
            states?: components["schemas"]["HaBridgeStateRecord"][];
        };
        /** HaBridgeStatisticRecord */
        HaBridgeStatisticRecord: {
            /** Bucket End */
            bucket_end?: string | null;
            /**
             * Bucket Start
             * Format: date-time
             */
            bucket_start: string;
            /** Entity Id */
            entity_id?: string | null;
            /** Entity Registry Id */
            entity_registry_id: string;
            /** Maximum */
            maximum?: string | null;
            /** Mean */
            mean?: string | null;
            /** Minimum */
            minimum?: string | null;
            /** Statistic Id */
            statistic_id: string;
            /** Sum */
            sum?: string | null;
            /** Unit */
            unit: string;
        };
        /** HaBridgeStatisticsPayload */
        HaBridgeStatisticsPayload: {
            /** Bridge Instance Id */
            bridge_instance_id: string;
            /**
             * Captured At
             * Format: date-time
             */
            captured_at: string;
            /**
             * Schema Version
             * @default 1.0
             */
            schema_version: string;
            /** Statistics */
            statistics?: components["schemas"]["HaBridgeStatisticRecord"][];
        };
        /** HaBridgeStatusModel */
        HaBridgeStatusModel: {
            /** Connected */
            connected: boolean;
            /** Enabled */
            enabled: boolean;
            /** Last Sync At */
            last_sync_at?: string | null;
            /** Reconnect Count */
            reconnect_count: number;
        };
        /** HaIngestRequest */
        HaIngestRequest: {
            /** Run Id */
            run_id?: string | null;
            /** Source System */
            source_system?: string | null;
            /** States */
            states: components["schemas"]["HaStateObject"][];
        };
        /** HaMetricValueModel */
        HaMetricValueModel: {
            /** Unit */
            unit: string;
            /** Value */
            value: number | null;
        };
        /** HaMqttStatusModel */
        HaMqttStatusModel: {
            /** Connected */
            connected: boolean;
            /** Contract Entity Count */
            contract_entity_count: number;
            /** Enabled */
            enabled: boolean;
            /** Entity Count */
            entity_count: number;
            /** Last Publish At */
            last_publish_at?: string | null;
            /** Publication Keys */
            publication_keys: string[];
            /** Publish Count */
            publish_count: number;
            /** Static Entity Count */
            static_entity_count: number;
        };
        /** HaStateObject */
        HaStateObject: {
            /** Attributes */
            attributes?: {
                [key: string]: unknown;
            } | null;
            /** Entity Id */
            entity_id: string;
            /** Last Changed */
            last_changed?: string | null;
            /** Last Updated */
            last_updated?: string | null;
            /** State */
            state: string;
        };
        /** Holiday */
        Holiday: {
            /** En */
            en: string;
            /** Fi */
            fi: string;
        };
        /** HomelabCostBenefitRequest */
        HomelabCostBenefitRequest: {
            /** Label */
            label?: string | null;
            /** Monthly Cost Delta */
            monthly_cost_delta: string;
        };
        /** HomelabRoiResponse */
        HomelabRoiResponse: {
            /** Rows */
            rows: components["schemas"]["HomelabRoiRow"][];
        };
        /** HomelabRoiRow */
        HomelabRoiRow: {
            /** Cost Per Healthy Service */
            cost_per_healthy_service?: string | null;
            /** Cost Per Tracked Workload */
            cost_per_tracked_workload?: string | null;
            /** Decision Cue */
            decision_cue: string;
            /** Healthy Service Count */
            healthy_service_count: number;
            /** Healthy Service Share */
            healthy_service_share?: string | null;
            /** Largest Workload Share */
            largest_workload_share?: string | null;
            /** Monthly Workload Cost */
            monthly_workload_cost: string;
            /** Needs Attention Count */
            needs_attention_count: number;
            /** Roi Score */
            roi_score?: string | null;
            /** Roi State */
            roi_state: string;
            /** Service Count */
            service_count: number;
            /** Tracked Workload Count */
            tracked_workload_count: number;
        };
        /** HouseholdCostModelResponse */
        HouseholdCostModelResponse: {
            /** Cost Type */
            cost_type?: string | null;
            /** Period Label */
            period_label?: string | null;
            /** Rows */
            rows: components["schemas"]["HouseholdCostModelRow"][];
        };
        /** HouseholdCostModelRow */
        HouseholdCostModelRow: {
            /** Amount */
            amount: string;
            /** Cost Type */
            cost_type: string;
            /** Currency */
            currency: string;
            /** Period Label */
            period_label: string;
            /** Source Domain */
            source_domain: string;
        };
        /** HouseholdOverviewResponse */
        HouseholdOverviewResponse: {
            /** As Of */
            as_of?: string | null;
            /**
             * As Of Status
             * @default current
             * @enum {string}
             */
            as_of_status: "current" | "snapshot" | "no_history" | "legacy_denomination_unavailable";
            /** Rows */
            rows: (components["schemas"]["HouseholdOverviewRow"] | components["schemas"]["HouseholdOverviewSnapshotRow"])[];
            snapshot?: components["schemas"]["PublicationSnapshotModel"] | null;
        };
        /** HouseholdOverviewRow */
        HouseholdOverviewRow: {
            /** Account Balance Direction */
            account_balance_direction: string;
            /** Balance Net Change */
            balance_net_change: string;
            /** Cashflow Expense */
            cashflow_expense: string;
            /** Cashflow Income */
            cashflow_income: string;
            /** Cashflow Net */
            cashflow_net: string;
            /** Currency */
            currency: string;
            /** Current Month */
            current_month: string;
            /** Subscription Total Monthly */
            subscription_total_monthly: string;
            /** Utility Cost Total */
            utility_cost_total: string;
        };
        /** HouseholdOverviewSnapshotRow */
        HouseholdOverviewSnapshotRow: {
            /** Account Balance Direction */
            account_balance_direction: string | null;
            /** Balance Net Change */
            balance_net_change: string | null;
            /** Cashflow Expense */
            cashflow_expense: string | null;
            /** Cashflow Income */
            cashflow_income: string | null;
            /** Cashflow Net */
            cashflow_net: string | null;
            /** Currency */
            currency: string | null;
            /** Current Month */
            current_month: string | null;
            /** Subscription Total Monthly */
            subscription_total_monthly: string | null;
            /** Utility Cost Total */
            utility_cost_total: string | null;
        };
        /** ImportChangeDayModel */
        ImportChangeDayModel: {
            /** Currency */
            currency: string;
            /** Date */
            date: string;
            /** In After */
            in_after: string;
            /** In Before */
            in_before: string;
            /** Out After */
            out_after: string;
            /** Out Before */
            out_before: string;
        };
        /** ImportChangeHeadlineModel */
        ImportChangeHeadlineModel: {
            /** After */
            after: string;
            /** Before */
            before: string;
            /** Currency */
            currency: string;
            /** Label */
            label: string;
        };
        /** ImportChangeModel */
        ImportChangeModel: {
            /**
             * Action
             * @enum {string}
             */
            action: "imported" | "taken_back" | "brought_back";
            /** Actor */
            actor?: string | null;
            /** At */
            at: string;
            /** Reason */
            reason?: string | null;
            /** Seq */
            seq?: number | null;
        };
        /** ImportChangeMonthModel */
        ImportChangeMonthModel: {
            /** Currency */
            currency: string;
            /** Expense After */
            expense_after: string;
            /** Expense Before */
            expense_before: string;
            /** Income After */
            income_after: string;
            /** Income Before */
            income_before: string;
            /** Month */
            month: string;
        };
        /** ImportChangePreviewModel */
        ImportChangePreviewModel: {
            /** Accounts Added */
            accounts_added?: string[];
            /** Accounts Gone */
            accounts_gone?: string[];
            /** Days */
            days?: components["schemas"]["ImportChangeDayModel"][];
            /** File Name */
            file_name: string;
            /** Headline */
            headline?: components["schemas"]["ImportChangeHeadlineModel"][];
            /** Months */
            months: components["schemas"]["ImportPreviewMonthModel"][];
            /** Rows Changed */
            rows_changed: number;
            /**
             * Rows Replaced
             * @default 0
             */
            rows_replaced: number;
            /** Rows Unchanged */
            rows_unchanged: number;
        };
        /** ImportChangeRequest */
        ImportChangeRequest: {
            /** Reason */
            reason?: string | null;
            /** Request Id */
            request_id?: string | null;
        };
        /** ImportChangeResultModel */
        ImportChangeResultModel: {
            /** Figures Updated */
            figures_updated: boolean;
            /** Message */
            message: string;
            run: components["schemas"]["ImportStateModel"];
            /**
             * Undecided
             * @default 0
             */
            undecided: number;
        };
        /** ImportHistoryEntryModel */
        ImportHistoryEntryModel: {
            /** Accounts */
            accounts?: string[];
            /**
             * Action
             * @enum {string}
             */
            action: "imported" | "taken_back" | "brought_back";
            /** Actor */
            actor?: string | null;
            /** At */
            at: string;
            /** Can Bring Back */
            can_bring_back: boolean;
            /** Can Take Back */
            can_take_back: boolean;
            /** Dataset Name */
            dataset_name: string;
            /** File Name */
            file_name: string;
            /** Note */
            note?: string | null;
            /** Reason */
            reason?: string | null;
            /** Run Id */
            run_id: string;
            /** Seq */
            seq?: number | null;
        };
        /** ImportHistoryModel */
        ImportHistoryModel: {
            /** Entries */
            entries: components["schemas"]["ImportHistoryEntryModel"][];
            /** Timezone */
            timezone: string;
            /** Total */
            total: number;
        };
        /** ImportPreviewMonthModel */
        ImportPreviewMonthModel: {
            /** Currency */
            currency: string;
            /** Expense After */
            expense_after: string;
            /** Expense Before */
            expense_before: string;
            /** Income After */
            income_after: string;
            /** Income Before */
            income_before: string;
            /** Known After */
            known_after: boolean;
            /** Known Before */
            known_before: boolean;
            /** Missing After */
            missing_after: string[];
            /** Missing Before */
            missing_before: string[];
            /** Month */
            month: string;
        };
        /** ImportStateModel */
        ImportStateModel: {
            /** Can Bring Back */
            can_bring_back: boolean;
            /** Can Take Back */
            can_take_back: boolean;
            /** Changes */
            changes: components["schemas"]["ImportChangeModel"][];
            /** File Name */
            file_name: string;
            /** Run Id */
            run_id: string;
            /** Taken Back */
            taken_back: boolean;
        };
        /** IncomeChangeRequest */
        IncomeChangeRequest: {
            /** Currency */
            currency?: string | null;
            /** Label */
            label?: string | null;
            /** Monthly Income Delta */
            monthly_income_delta: string;
            /** Projection Months */
            projection_months?: number | null;
        };
        /** IngestionDefinitionRequest */
        IngestionDefinitionRequest: {
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Failed Path */
            failed_path?: string | null;
            /**
             * File Pattern
             * @default *.csv
             */
            file_pattern: string;
            /** Ingestion Definition Id */
            ingestion_definition_id: string;
            /** Output File Name */
            output_file_name?: string | null;
            /** Poll Interval Seconds */
            poll_interval_seconds?: number | null;
            /** Processed Path */
            processed_path?: string | null;
            /** Request Headers */
            request_headers?: components["schemas"]["RequestHeaderRequest"][];
            /** Request Method */
            request_method?: string | null;
            /** Request Timeout Seconds */
            request_timeout_seconds?: number | null;
            /** Request Url */
            request_url?: string | null;
            /** Response Format */
            response_format?: string | null;
            /** Schedule Mode */
            schedule_mode: string;
            /** Source Asset Id */
            source_asset_id: string;
            /** Source Name */
            source_name?: string | null;
            /**
             * Source Path
             * @default
             */
            source_path: string;
            /** Transport */
            transport: string;
        };
        /** LoanOverviewResponse */
        LoanOverviewResponse: {
            /** Rows */
            rows: components["schemas"]["LoanOverviewRow"][];
        };
        /** LoanOverviewRow */
        LoanOverviewRow: {
            /** Currency */
            currency: string;
            /** Current Balance Estimate */
            current_balance_estimate: string;
            /** Lender */
            lender: string;
            /** Loan Id */
            loan_id: string;
            /** Loan Name */
            loan_name: string;
            /** Monthly Payment */
            monthly_payment: string;
            /** Original Principal */
            original_principal: string;
            /** Remaining Months */
            remaining_months: number;
            /** Total Interest Paid */
            total_interest_paid: string;
            /** Total Interest Projected */
            total_interest_projected: string;
        };
        /** LoanRepaymentVarianceRow */
        LoanRepaymentVarianceRow: {
            /** Actual Balance Estimate */
            actual_balance_estimate: string;
            /** Actual Payment */
            actual_payment: string;
            /** Currency */
            currency: string;
            /** Loan Id */
            loan_id: string;
            /** Loan Name */
            loan_name: string;
            /** Projected Balance */
            projected_balance: string;
            /** Projected Payment */
            projected_payment: string;
            /** Repayment Month */
            repayment_month: string;
            /** Variance */
            variance: string;
        };
        /** LoanScheduleProjectedRow */
        LoanScheduleProjectedRow: {
            /** Currency */
            currency: string;
            /** Interest Portion */
            interest_portion: string;
            /** Loan Id */
            loan_id: string;
            /** Loan Name */
            loan_name: string;
            /** Payment */
            payment: string;
            /** Payment Date */
            payment_date: string;
            /** Period */
            period: number;
            /** Principal Portion */
            principal_portion: string;
            /** Remaining Balance */
            remaining_balance: string;
        };
        /** LoanScheduleResponse */
        LoanScheduleResponse: {
            /** Loan Id */
            loan_id: string;
            /** Rows */
            rows: components["schemas"]["LoanScheduleProjectedRow"][];
        };
        /** LoanVarianceResponse */
        LoanVarianceResponse: {
            /** Loan Id */
            loan_id?: string | null;
            /** Rows */
            rows: components["schemas"]["LoanRepaymentVarianceRow"][];
        };
        /** LoanWhatIfRequest */
        LoanWhatIfRequest: {
            /** Annual Rate */
            annual_rate?: string | null;
            /** Extra Repayment */
            extra_repayment?: string | null;
            /** Label */
            label?: string | null;
            /** Loan Id */
            loan_id: string;
            /** Term Months */
            term_months?: number | null;
        };
        /** LocalUserCreateRequest */
        LocalUserCreateRequest: {
            /** Password */
            password: string;
            role: components["schemas"]["UserRole"];
            /** Username */
            username: string;
        };
        /** LocalUserModel */
        LocalUserModel: {
            /** Auth Provider */
            auth_provider: string;
            /** Created At */
            created_at: string;
            /** Enabled */
            enabled: boolean;
            /** Last Login At */
            last_login_at?: string | null;
            /** Role */
            role: string;
            /** User Id */
            user_id: string;
            /** Username */
            username: string;
        };
        /** LocalUserPasswordResetRequest */
        LocalUserPasswordResetRequest: {
            /** Password */
            password: string;
        };
        /** LocalUserResponseModel */
        LocalUserResponseModel: {
            user: components["schemas"]["LocalUserModel"];
        };
        /** LocalUserUpdateRequest */
        LocalUserUpdateRequest: {
            /** Enabled */
            enabled?: boolean | null;
            role?: components["schemas"]["UserRole"] | null;
        };
        /** LoginRequest */
        LoginRequest: {
            /** Password */
            password: string;
            /** Username */
            username: string;
        };
        /** MissingAccount */
        MissingAccount: {
            /** Account */
            account: string;
            /** Known From */
            known_from: string | null;
            /** Known To */
            known_to: string | null;
            /** Known To Basis */
            known_to_basis: ("stated" | "rows") | null;
        };
        /** MonthTotals */
        MonthTotals: {
            /** Accounts Partly */
            accounts_partly: number;
            /** Accounts Total */
            accounts_total: number;
            /**
             * Accounts Whole
             * @description Accounts known for every day so far.
             */
            accounts_whole: number;
            /**
             * Complete
             * @description The month is over and every account knows it.
             */
            complete: boolean;
            /**
             * In
             * @description None: not known.
             */
            in: string | null;
            /** Month */
            month: string;
            /** Moves */
            moves: number | null;
            /** Moves In */
            moves_in: string | null;
            /** Moves Out */
            moves_out: string | null;
            /** Net */
            net: string | null;
            /** Out */
            out: string | null;
            /** Rows */
            rows: number | null;
        };
        /** MonthlyCashflowByCounterpartyResponse */
        MonthlyCashflowByCounterpartyResponse: {
            /** Counterparty */
            counterparty?: string | null;
            /** From Month */
            from_month?: string | null;
            /** Rows */
            rows: components["schemas"]["MonthlyCashflowByCounterpartyRow"][];
            /** To Month */
            to_month?: string | null;
        };
        /** MonthlyCashflowByCounterpartyRow */
        MonthlyCashflowByCounterpartyRow: {
            /** Booking Month */
            booking_month: string;
            /** Counterparty Name */
            counterparty_name: string;
            /** Currency */
            currency: string;
            /** Expense */
            expense: string;
            /** Income */
            income: string;
            /** Net */
            net: string;
            /** Transaction Count */
            transaction_count: number;
        };
        /** MonthlyCashflowResponse */
        MonthlyCashflowResponse: {
            /** From Month */
            from_month?: string | null;
            /** Rows */
            rows: components["schemas"]["MonthlyCashflowRow"][];
            /** To Month */
            to_month?: string | null;
        };
        /** MonthlyCashflowRow */
        MonthlyCashflowRow: {
            /** Booking Month */
            booking_month: string;
            /** Currency */
            currency: string;
            /** Expense */
            expense: string;
            /** Income */
            income: string;
            /** Net */
            net: string;
            /** Transaction Count */
            transaction_count: number;
        };
        /** MorningBriefResponseModel */
        MorningBriefResponseModel: {
            /** As Of */
            as_of: string;
            /** Content Hash */
            content_hash: string;
            counts: components["schemas"]["BriefCountsModel"];
            /** Generated At */
            generated_at: string;
            /** Headline */
            headline: string;
            /**
             * Overall Severity
             * @enum {string}
             */
            overall_severity: "info" | "notice" | "warning" | "critical";
            /** Schema Version */
            schema_version: string;
            /** Sections */
            sections: components["schemas"]["BriefSectionModel"][];
            /**
             * Timezone
             * @description IANA zone of as_of and every date in the brief (HOMELAB_ANALYTICS_HOUSEHOLD_TIMEZONE).
             */
            timezone: string;
        };
        /** OpenOverlapModel */
        OpenOverlapModel: {
            /** File Name */
            file_name: string;
            /** Questions */
            questions: number;
            /** Run Id */
            run_id: string;
        };
        /** OpenOverlapsModel */
        OpenOverlapsModel: {
            /** Files */
            files: components["schemas"]["OpenOverlapModel"][];
            /** Waiting */
            waiting: components["schemas"]["WaitingFileModel"][];
        };
        /** OperatingBaselineResponse */
        OperatingBaselineResponse: {
            /** Rows */
            rows: components["schemas"]["CurrentOperatingBaselineRow"][];
        };
        /** OverlapAnswerRequest */
        OverlapAnswerRequest: {
            /** Answers */
            answers?: components["schemas"]["SameBookingAnswer"][];
            /**
             * Leave Out
             * @default false
             */
            leave_out: boolean;
            /** Request Id */
            request_id?: string | null;
            /** Take Back */
            take_back?: string[];
        };
        /** OverlapApartModel */
        OverlapApartModel: {
            /** Others */
            others: components["schemas"]["OverlapRowModel"][];
            row: components["schemas"]["OverlapRowModel"];
        };
        /** OverlapModel */
        OverlapModel: {
            /**
             * Already
             * @default 0
             */
            already: number;
            /** Apart */
            apart?: components["schemas"]["OverlapApartModel"][];
            /** File Name */
            file_name: string;
            /** Imported As */
            imported_as?: string | null;
            /**
             * New
             * @default 0
             */
            new: number;
            /** Pairs */
            pairs?: components["schemas"]["OverlapPairModel"][];
            /** Questions */
            questions?: components["schemas"]["OverlapQuestionModel"][];
            /** Repeated */
            repeated?: components["schemas"]["OverlapRepeatedModel"][];
            /** Run Id */
            run_id: string;
            /**
             * State
             * @enum {string}
             */
            state: "waiting" | "imported" | "taken_back" | "counts";
            /**
             * Undecided
             * @default 0
             */
            undecided: number;
        };
        /** OverlapNumberModel */
        OverlapNumberModel: {
            /** Answers */
            answers: components["schemas"]["OverlapRowAnswerModel"][];
            /** Bookings */
            bookings: number;
        };
        /** OverlapPairModel */
        OverlapPairModel: {
            partner: components["schemas"]["OverlapRowModel"];
            row: components["schemas"]["OverlapRowModel"];
            /**
             * Why
             * @enum {string}
             */
            why: "same_day" | "same_day_near_end" | "near_day" | "answered";
        };
        /** OverlapQuestionModel */
        OverlapQuestionModel: {
            /** Candidates */
            candidates: components["schemas"]["OverlapRowModel"][];
            /**
             * Certain
             * @default false
             */
            certain: boolean;
            row: components["schemas"]["OverlapRowModel"];
            /** Suggested */
            suggested?: string | null;
        };
        /**
         * OverlapRepeatedModel
         * @description Equal amounts near the end of a file: only a person knows how many there were.
         */
        OverlapRepeatedModel: {
            /** Choices */
            choices: components["schemas"]["OverlapNumberModel"][];
            /** Months Open */
            months_open: boolean;
            /** Others */
            others: components["schemas"]["OverlapRowModel"][];
            /** Rows */
            rows: components["schemas"]["OverlapRowModel"][];
        };
        /** OverlapResultModel */
        OverlapResultModel: {
            /** Figures Updated */
            figures_updated: boolean;
            /** Run Id */
            run_id: string;
            /**
             * State
             * @enum {string}
             */
            state: "waiting" | "counts";
            /**
             * Undecided
             * @default 0
             */
            undecided: number;
        };
        /** OverlapRowAnswerModel */
        OverlapRowAnswerModel: {
            /** Row */
            row: string;
            /** Same As */
            same_as?: string | null;
        };
        /** OverlapRowModel */
        OverlapRowModel: {
            /** Amount */
            amount: string;
            /** Booked At */
            booked_at: string;
            /** Currency */
            currency: string;
            /** File Name */
            file_name: string;
            /** Key */
            key: string;
            /** Payee */
            payee: string;
        };
        /** OwnAccountAnswerModel */
        OwnAccountAnswerModel: {
            /** Account Id */
            account_id?: string | null;
            /** Answer Id */
            answer_id: string;
            /** Changes */
            changes: components["schemas"]["OwnAccountChangeModel"][];
            /** Ends */
            ends: string;
            /** Left Out Count */
            left_out_count: number;
            /** Left Out Totals */
            left_out_totals: components["schemas"]["OwnAccountTotalModel"][];
            /** No File */
            no_file: boolean;
            /** Not Found */
            not_found: components["schemas"]["OwnAccountNotFoundModel"][];
            /** Own */
            own: boolean;
            /** Payee */
            payee: string;
            /** Taken Back */
            taken_back: boolean;
        };
        /** OwnAccountAnswerRequest */
        OwnAccountAnswerRequest: {
            /** Account Id */
            account_id?: string | null;
            /** Own */
            own: boolean;
            /** Request Id */
            request_id?: string | null;
        };
        /** OwnAccountChangeModel */
        OwnAccountChangeModel: {
            /** Account Id */
            account_id?: string | null;
            /**
             * Action
             * @enum {string}
             */
            action: "answered" | "taken_back" | "brought_back";
            /** Actor */
            actor: string;
            /** At */
            at: string;
            /** Own */
            own?: boolean | null;
            /** Seq */
            seq: number;
        };
        /** OwnAccountNotFoundModel */
        OwnAccountNotFoundModel: {
            /** Amount */
            amount: string;
            /** Booked At */
            booked_at: string;
            /** Currency */
            currency: string;
            /** Payee */
            payee: string;
        };
        /** OwnAccountOptionModel */
        OwnAccountOptionModel: {
            /** Account Id */
            account_id: string;
            /** Count */
            count: number;
            /** Totals */
            totals: components["schemas"]["OwnAccountTotalModel"][];
        };
        /** OwnAccountPreviewModel */
        OwnAccountPreviewModel: {
            /** Months */
            months: components["schemas"]["ImportChangeMonthModel"][];
        };
        /** OwnAccountQuestionModel */
        OwnAccountQuestionModel: {
            /** Accounts */
            accounts: components["schemas"]["OwnAccountOptionModel"][];
            /** Ends */
            ends: string;
            /** Payee */
            payee: string;
            /** Row Number */
            row_number: number;
            /** Run Id */
            run_id: string;
        };
        /** OwnAccountResultModel */
        OwnAccountResultModel: {
            /** Answer Id */
            answer_id: string;
            /** Figures Updated */
            figures_updated: boolean;
            /** Message */
            message: string;
        };
        /** OwnAccountTotalModel */
        OwnAccountTotalModel: {
            /** Amount */
            amount: string;
            /** Currency */
            currency: string;
        };
        /** OwnAccountsModel */
        OwnAccountsModel: {
            /** Answers */
            answers: components["schemas"]["OwnAccountAnswerModel"][];
            /** Questions */
            questions: components["schemas"]["OwnAccountQuestionModel"][];
        };
        /** PackActionRequest */
        PackActionRequest: {
            /**
             * Action
             * @enum {string}
             */
            action: "install" | "upgrade" | "rollback" | "disable" | "enable" | "pin" | "unpin";
            /**
             * Reason
             * @description Why the operator is making this change; stored in the history.
             */
            reason: string;
            /**
             * Version
             * @description Target version for install/upgrade; defaults to the newest cached version.
             */
            version?: string | null;
        };
        /** PackActionResultModel */
        PackActionResultModel: {
            event: components["schemas"]["PackLifecycleEventModel"];
            installation: components["schemas"]["PackInstallationRecordModel"];
            plan: components["schemas"]["PackPlanModel"];
        };
        /** PackCatalogItemModel */
        PackCatalogItemModel: {
            /** Description */
            description: string;
            /** Display Name */
            display_name: string;
            installation: components["schemas"]["PackInstallationModel"] | null;
            /** Installed Version Cached */
            installed_version_cached: boolean;
            /** Latest Version */
            latest_version: string | null;
            /** Pack Key */
            pack_key: string;
            /** Pack Kind */
            pack_kind: string;
            /**
             * State
             * @enum {string}
             */
            state: "not_installed" | "enabled" | "disabled";
            /** Trust Level */
            trust_level: string;
            /** Upgrade Available */
            upgrade_available: boolean;
            /** Versions */
            versions: components["schemas"]["PackVersionModel"][];
        };
        /** PackCatalogModel */
        PackCatalogModel: {
            /** Packs */
            packs: components["schemas"]["PackCatalogItemModel"][];
            /** Platform Packs */
            platform_packs: components["schemas"]["PlatformPackModel"][];
            /** Platform Version */
            platform_version: string;
            registry: components["schemas"]["PackRegistrySummaryModel"];
        };
        /** PackCompatibilitySnapshotModel */
        PackCompatibilitySnapshotModel: {
            /** Checked At */
            checked_at: string;
            /** Issues */
            issues: string[];
            /** Platform Version */
            platform_version: string;
            /**
             * Status
             * @enum {string}
             */
            status: "compatible" | "warning" | "incompatible";
            /** Warnings */
            warnings: string[];
        };
        /** PackDiagnosticModel */
        PackDiagnosticModel: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Pack Key */
            pack_key?: string | null;
            /** Publication Key */
            publication_key?: string | null;
            /**
             * Severity
             * @enum {string}
             */
            severity: "blocking" | "warning";
        };
        /** PackHistoryModel */
        PackHistoryModel: {
            /** Events */
            events: components["schemas"]["PackLifecycleEventModel"][];
        };
        /** PackInstallationModel */
        PackInstallationModel: {
            /** Available Versions */
            available_versions: string[];
            compatibility_snapshot: components["schemas"]["PackCompatibilitySnapshotModel"];
            /** Enabled */
            enabled: boolean;
            /** Entry Digest */
            entry_digest: string;
            /** Extension Registry Revision Id */
            extension_registry_revision_id: string;
            /** Extension Registry Source Id */
            extension_registry_source_id: string;
            /** Installed At */
            installed_at: string;
            /** Installed Version */
            installed_version: string;
            /** Pinned Version */
            pinned_version: string | null;
            /** Previous Version */
            previous_version: string | null;
            /**
             * State
             * @enum {string}
             */
            state: "enabled" | "disabled";
            /** Updated At */
            updated_at: string;
        };
        /** PackInstallationRecordModel */
        PackInstallationRecordModel: {
            /** Available Versions */
            available_versions: string[];
            compatibility_snapshot: components["schemas"]["PackCompatibilitySnapshotModel"];
            /** Enabled */
            enabled: boolean;
            /** Entry Digest */
            entry_digest: string;
            /** Extension Registry Revision Id */
            extension_registry_revision_id: string;
            /** Extension Registry Source Id */
            extension_registry_source_id: string;
            /** Installed At */
            installed_at: string;
            /** Installed Version */
            installed_version: string;
            /** Pack Key */
            pack_key: string;
            /** Pinned Version */
            pinned_version: string | null;
            /** Previous Version */
            previous_version: string | null;
            /**
             * State
             * @enum {string}
             */
            state: "enabled" | "disabled";
            /** Updated At */
            updated_at: string;
        };
        /** PackLifecycleEventModel */
        PackLifecycleEventModel: {
            /** Action */
            action: string;
            /** Actor */
            actor: string;
            /** Actor Auth Provider */
            actor_auth_provider: string;
            /** Actor Authenticated */
            actor_authenticated: boolean;
            /** Actor Role */
            actor_role: string | null;
            compatibility_snapshot: components["schemas"]["PackCompatibilitySnapshotModel"];
            /** Entry Digest */
            entry_digest: string | null;
            /** Event Id */
            event_id: string;
            /** Extension Registry Revision Id */
            extension_registry_revision_id: string | null;
            /** Extension Registry Source Id */
            extension_registry_source_id: string | null;
            /** From Version */
            from_version: string | null;
            /** Occurred At */
            occurred_at: string;
            /**
             * Outcome
             * @enum {string}
             */
            outcome: "applied" | "refused";
            /** Pack Key */
            pack_key: string;
            plan: components["schemas"]["PackPlanModel"];
            /** Reason */
            reason: string;
            /** To Version */
            to_version: string | null;
        };
        /** PackPlanModel */
        PackPlanModel: {
            /** Action */
            action: string;
            /** Allowed */
            allowed: boolean;
            /** Checked At */
            checked_at: string;
            /**
             * Compatibility Status
             * @enum {string}
             */
            compatibility_status: "compatible" | "warning" | "incompatible";
            /** Contracts Affected */
            contracts_affected: string[];
            /** Diagnostics */
            diagnostics: components["schemas"]["PackDiagnosticModel"][];
            /** From Enabled */
            from_enabled: boolean | null;
            /** From Version */
            from_version: string | null;
            /** Pack Key */
            pack_key: string;
            /** Platform Version */
            platform_version: string;
            /** Publication Changes */
            publication_changes: components["schemas"]["PackPublicationChangeModel"][];
            source: components["schemas"]["PackPlanSourceModel"] | null;
            /** To Enabled */
            to_enabled: boolean | null;
            /** To Version */
            to_version: string | null;
        };
        /** PackPlanRequest */
        PackPlanRequest: {
            /**
             * Action
             * @enum {string}
             */
            action: "install" | "upgrade" | "rollback" | "disable" | "enable" | "pin" | "unpin";
            /**
             * Version
             * @description Target version for install/upgrade; defaults to the newest cached version.
             */
            version?: string | null;
        };
        /** PackPlanSourceModel */
        PackPlanSourceModel: {
            /** Entry Digest */
            entry_digest: string;
            /** Extension Registry Revision Id */
            extension_registry_revision_id: string;
            /** Extension Registry Source Id */
            extension_registry_source_id: string;
            /** Source Name */
            source_name: string;
        };
        /** PackPublicationChangeModel */
        PackPublicationChangeModel: {
            /** Breaking */
            breaking: boolean;
            /**
             * Change
             * @enum {string}
             */
            change: "added" | "removed" | "schema_changed" | "unchanged";
            /** Dependents */
            dependents: string[];
            /** From Schema Version */
            from_schema_version: string | null;
            /** Publication Key */
            publication_key: string;
            /** To Schema Version */
            to_schema_version: string | null;
        };
        /** PackPublicationContractModel */
        PackPublicationContractModel: {
            /** Publication Key */
            publication_key: string;
            /** Schema Version */
            schema_version: string;
        };
        /** PackRegistrySummaryModel */
        PackRegistrySummaryModel: {
            /** Entries */
            entries: number;
            /** Errors */
            errors: string[];
            /** Revisions Scanned */
            revisions_scanned: number;
            /** Sources Scanned */
            sources_scanned: number;
        };
        /** PackVersionModel */
        PackVersionModel: {
            /**
             * Compatibility Status
             * @enum {string}
             */
            compatibility_status: "compatible" | "warning" | "incompatible";
            /** Dependencies */
            dependencies: string[];
            /** Entry Digest */
            entry_digest: string;
            /** Extension Registry Revision Id */
            extension_registry_revision_id: string;
            /** Extension Registry Source Id */
            extension_registry_source_id: string;
            /** Issues */
            issues: string[];
            /** Publications */
            publications: components["schemas"]["PackPublicationContractModel"][];
            /**
             * Relation
             * @enum {string}
             */
            relation: "available" | "installed" | "upgrade" | "rollback" | "older";
            /** Requires Platform Version */
            requires_platform_version: string;
            /** Requires Publications */
            requires_publications: string[];
            /** Source Name */
            source_name: string;
            /** Version */
            version: string;
            /** Warnings */
            warnings: string[];
        };
        /** Period */
        Period: {
            /**
             * Basis
             * @description rows: known up to the file's last row only.
             * @enum {string}
             */
            basis: "stated" | "rows";
            /**
             * From
             * Format: date
             */
            from: string;
            /**
             * To
             * Format: date
             */
            to: string;
        };
        /** PlatformPackModel */
        PlatformPackModel: {
            /** Name */
            name: string;
            /** Publication Count */
            publication_count: number;
            /** Version */
            version: string;
        };
        /** PolicyCreateRequest */
        PolicyCreateRequest: {
            /** Creator */
            creator?: string | null;
            /** Description */
            description?: string | null;
            /** Display Name */
            display_name: string;
            /** Policy Kind */
            policy_kind: string;
            /** Rule Document */
            rule_document: {
                [key: string]: unknown;
            };
            /**
             * Rule Schema Version
             * @default 1.0
             */
            rule_schema_version: string;
        };
        /** PolicyPreviewRequest */
        PolicyPreviewRequest: {
            /** Rule Document */
            rule_document: {
                [key: string]: unknown;
            };
        };
        /** PolicyUpdateRequest */
        PolicyUpdateRequest: {
            /** Description */
            description?: string | null;
            /** Display Name */
            display_name?: string | null;
            /** Enabled */
            enabled?: boolean | null;
            /** Policy Kind */
            policy_kind?: string | null;
            /** Rule Document */
            rule_document?: {
                [key: string]: unknown;
            } | null;
            /** Rule Schema Version */
            rule_schema_version?: string | null;
        };
        /** PromotionResultModel */
        PromotionResultModel: {
            /** Facts Loaded */
            facts_loaded: number;
            file_outcome?: components["schemas"]["FileOutcomeModel"] | null;
            /** Marts Refreshed */
            marts_refreshed: string[];
            /** Publication Keys */
            publication_keys: string[];
            /** Run Id */
            run_id?: string | null;
            /** Skip Reason */
            skip_reason?: string | null;
            /** Skipped */
            skipped: boolean;
            /** Source Asset Id */
            source_asset_id?: string | null;
        };
        /** ProposalChangeDataModel */
        ProposalChangeDataModel: {
            /** Action Id */
            action_id: string;
            /** Actor */
            actor?: string | null;
            /** Actor Auth Provider */
            actor_auth_provider?: string | null;
            /** Adapter */
            adapter: string;
            /**
             * Effect State
             * @enum {string}
             */
            effect_state: "proposed" | "accepted" | "rejected";
            /**
             * Kind
             * @enum {string}
             */
            kind: "drafted" | "refreshed" | "reopened" | "approved" | "dismissed" | "release_failed";
            /** Occurred At */
            occurred_at: string;
            /** Origin */
            origin: string;
            /** Proposal Path */
            proposal_path: string;
            /** Reason */
            reason?: string | null;
            /** Repo Id */
            repo_id: string;
            /**
             * Schema Version
             * @constant
             */
            schema_version: "hla-action-proposal-event/v1";
            /** Sequence */
            sequence: number;
            /** Source Kind */
            source_kind: string;
            /**
             * Status
             * @enum {string}
             */
            status: "pending" | "approved" | "dismissed";
            /** Title */
            title: string;
        };
        /** ProposalChangeEventModel */
        ProposalChangeEventModel: {
            data: components["schemas"]["ProposalChangeDataModel"];
            /** Event Id */
            event_id: string;
            /** Terminal */
            terminal: boolean;
        };
        /** ProposalChangeRowModel */
        ProposalChangeRowModel: {
            /** After */
            after?: string | null;
            /** Before */
            before?: string | null;
            /** Changes */
            changes: boolean;
            /** Field */
            field: string;
            /** Label */
            label: string;
        };
        /**
         * ProposalChangesFeedModel
         * @description ``resource-changes/v1`` page of the proposal queue's history.
         */
        ProposalChangesFeedModel: {
            /** Events */
            events: components["schemas"]["ProposalChangeEventModel"][];
            /** Next Cursor */
            next_cursor: string;
            /** Reference */
            reference: string;
            /**
             * Schema Version
             * @constant
             */
            schema_version: "resource-changes/v1";
        };
        /** ProposalEffectModel */
        ProposalEffectModel: {
            /** Adapter */
            adapter: string;
            /** External Effect */
            external_effect: boolean;
            /**
             * Kind
             * @enum {string}
             */
            kind: "in_registry_only" | "release_ha_approval" | "adapter_release";
            /** Summary */
            summary: string;
        };
        /** ProposalEvidenceModel */
        ProposalEvidenceModel: {
            at_draft: components["schemas"]["ProposalTrustAtDraftModel"];
            /** Contract Path */
            contract_path?: string | null;
            /** Display Name */
            display_name?: string | null;
            /** Known */
            known: boolean;
            /** Lineage Path */
            lineage_path?: string | null;
            now?: components["schemas"]["PublicationTrustModel"] | null;
            /** Publication Key */
            publication_key: string;
        };
        /** ProposalHistoryEventModel */
        ProposalHistoryEventModel: {
            /** Actor */
            actor?: string | null;
            /** Actor Auth Provider */
            actor_auth_provider?: string | null;
            /** At */
            at: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "drafted" | "refreshed" | "reopened" | "approved" | "dismissed" | "release_failed";
            /** Reason */
            reason?: string | null;
        };
        /** ProposalProvenanceInputModel */
        ProposalProvenanceInputModel: {
            /** Assessed At */
            assessed_at?: string | null;
            /** Confidence Verdict At Draft */
            confidence_verdict_at_draft?: string | null;
            /** Freshness State At Draft */
            freshness_state_at_draft?: string | null;
            /** Publication Keys */
            publication_keys?: string[];
        };
        /** ProposalProvenanceModel */
        ProposalProvenanceModel: {
            /** Assessed At */
            assessed_at?: string | null;
            /** Confidence Verdict At Draft */
            confidence_verdict_at_draft?: string | null;
            /** Freshness State At Draft */
            freshness_state_at_draft?: string | null;
            /** Publication Keys */
            publication_keys?: string[];
            /** Trust Source */
            trust_source?: ("server_stamped" | "proposer_supplied") | null;
        };
        /** ProposalResolutionModel */
        ProposalResolutionModel: {
            /** Reason */
            reason?: string | null;
        };
        /** ProposalReviewTrustModel */
        ProposalReviewTrustModel: {
            /** Caveats */
            caveats?: string[];
            /**
             * Guidance
             * @enum {string}
             */
            guidance: "state_as_current" | "state_with_caveat" | "do_not_state_as_current" | "trust_unknown";
            /** Guidance Detail */
            guidance_detail: string;
        };
        /** ProposalTrustAtDraftModel */
        ProposalTrustAtDraftModel: {
            /** Assessed At */
            assessed_at?: string | null;
            /** Confidence Verdict */
            confidence_verdict?: string | null;
            /** Freshness State */
            freshness_state?: string | null;
        };
        /** PublicationColumnContractModel */
        PublicationColumnContractModel: {
            /** Aggregation */
            aggregation?: string | null;
            /** Description */
            description: string;
            /** Filterable */
            filterable: boolean;
            /** Grain */
            grain?: string | null;
            /** Json Type */
            json_type: string;
            /** Name */
            name: string;
            /** Nullable */
            nullable: boolean;
            /** Semantic Role */
            semantic_role: string;
            /** Sortable */
            sortable: boolean;
            /** Storage Type */
            storage_type: string;
            /** Unit */
            unit?: string | null;
        };
        /** PublicationContractModel */
        PublicationContractModel: {
            /** Assessed At */
            assessed_at?: string | null;
            /** Columns */
            columns: components["schemas"]["PublicationColumnContractModel"][];
            /** Completeness Pct */
            completeness_pct?: number | null;
            /** Confidence Verdict */
            confidence_verdict?: string | null;
            /** Description */
            description?: string | null;
            /** Display Name */
            display_name: string;
            /** Freshness State */
            freshness_state?: string | null;
            /** Lineage Required */
            lineage_required: boolean;
            /** Pack Name */
            pack_name?: string | null;
            /** Pack Version */
            pack_version?: string | null;
            /** Publication Key */
            publication_key: string;
            /** Relation Name */
            relation_name: string;
            /** Renderer Hints */
            renderer_hints: {
                [key: string]: string;
            };
            /** Retention Policy */
            retention_policy: string;
            /** Schema Name */
            schema_name: string;
            /** Schema Version */
            schema_version: string;
            /** Supported Renderers */
            supported_renderers: string[];
            /** Ui Descriptor Keys */
            ui_descriptor_keys: string[];
            /** Visibility */
            visibility: string;
        };
        /** PublicationContractsResponse */
        PublicationContractsResponse: {
            /** Publication Contracts */
            publication_contracts: components["schemas"]["PublicationContractModel"][];
        };
        /** PublicationDefinitionRequest */
        PublicationDefinitionRequest: {
            /** Description */
            description?: string | null;
            /** Name */
            name: string;
            /** Publication Definition Id */
            publication_definition_id: string;
            /** Publication Key */
            publication_key: string;
            /** Transformation Package Id */
            transformation_package_id: string;
        };
        /** PublicationSemanticIndexEntryModel */
        PublicationSemanticIndexEntryModel: {
            publication: components["schemas"]["PublicationContractModel"];
            /** Search Terms */
            search_terms: string[];
            /** Summary */
            summary: string;
            /** Supported Renderers */
            supported_renderers: string[];
            /** Ui Descriptor Keys */
            ui_descriptor_keys: string[];
        };
        /** PublicationSemanticIndexResponse */
        PublicationSemanticIndexResponse: {
            /** Publication Index */
            publication_index: components["schemas"]["PublicationSemanticIndexEntryModel"][];
            /** Query */
            query?: string | null;
            /** Renderer */
            renderer?: string | null;
            /** Ui Descriptor Key */
            ui_descriptor_key?: string | null;
        };
        /**
         * PublicationSnapshotModel
         * @description Which dated snapshot an as-of read was served from.
         */
        PublicationSnapshotModel: {
            /** Captured At */
            captured_at: string;
            /**
             * Dropped Columns
             * @default []
             */
            dropped_columns: string[];
            /**
             * Incompatible Columns
             * @default []
             */
            incompatible_columns: string[];
            /**
             * Missing Columns
             * @default []
             */
            missing_columns: string[];
            /**
             * Projected
             * @default false
             */
            projected: boolean;
            /** Publication Key */
            publication_key: string;
            /** Reference Month */
            reference_month: string;
            /** Row Count */
            row_count: number;
            /** Run Id */
            run_id?: string | null;
            /**
             * Taken Back Files
             * @default []
             */
            taken_back_files: string[];
        };
        /** PublicationTrustModel */
        PublicationTrustModel: {
            /** Assessed At */
            assessed_at?: string | null;
            /** Completeness Pct */
            completeness_pct?: number | null;
            /** Completeness State */
            completeness_state?: string | null;
            /** Confidence Verdict */
            confidence_verdict?: string | null;
            /** Freshness State */
            freshness_state?: string | null;
            /**
             * Guidance
             * @enum {string}
             */
            guidance: "state_as_current" | "state_with_caveat" | "do_not_state_as_current" | "trust_unknown";
            /** Guidance Detail */
            guidance_detail: string;
            /** Publication Key */
            publication_key: string;
            /** Validation State */
            validation_state?: string | null;
        };
        /** RecentChangesResponse */
        RecentChangesResponse: {
            /** As Of */
            as_of?: string | null;
            /**
             * As Of Status
             * @default current
             * @enum {string}
             */
            as_of_status: "current" | "snapshot" | "no_history" | "legacy_denomination_unavailable";
            /** Rows */
            rows: (components["schemas"]["RecentSignificantChangeRow"] | components["schemas"]["RecentSignificantChangeSnapshotRow"])[];
            snapshot?: components["schemas"]["PublicationSnapshotModel"] | null;
        };
        /** RecentLargeTransactionsResponse */
        RecentLargeTransactionsResponse: {
            /** Rows */
            rows: components["schemas"]["RecentLargeTransactionsRow"][];
        };
        /** RecentLargeTransactionsRow */
        RecentLargeTransactionsRow: {
            /** Account Id */
            account_id: string;
            /** Amount */
            amount: string;
            /** Booked At */
            booked_at: string;
            /** Booking Month */
            booking_month: string;
            /** Counterparty Name */
            counterparty_name: string;
            /** Currency */
            currency: string;
            /** Description */
            description?: string | null;
            /** Direction */
            direction: string;
            /** Transaction Id */
            transaction_id: string;
        };
        /** RecentSignificantChangeRow */
        RecentSignificantChangeRow: {
            /** Change Pct */
            change_pct?: string | null;
            /** Change Type */
            change_type: string;
            /** Currency */
            currency: string;
            /** Current Value */
            current_value: string;
            /** Description */
            description: string;
            /** Direction */
            direction: string;
            /** Period */
            period: string;
            /** Previous Value */
            previous_value: string;
        };
        /** RecentSignificantChangeSnapshotRow */
        RecentSignificantChangeSnapshotRow: {
            /** Change Pct */
            change_pct?: string | null;
            /** Change Type */
            change_type: string | null;
            /** Currency */
            currency: string | null;
            /** Current Value */
            current_value: string | null;
            /** Description */
            description: string | null;
            /** Direction */
            direction: string | null;
            /** Period */
            period: string | null;
            /** Previous Value */
            previous_value: string | null;
        };
        /** RecountModel */
        RecountModel: {
            /** Bookings */
            bookings: components["schemas"]["RecountedBookingModel"][];
            /** Made At */
            made_at: string;
            /** Months */
            months: components["schemas"]["RecountedMonthModel"][];
            /** Recount Id */
            recount_id: string;
        };
        /** RecountedBookingModel */
        RecountedBookingModel: {
            /** Account */
            account: string;
            /** Amount */
            amount: string;
            /** Booked At */
            booked_at: string;
            /** Currency */
            currency: string;
            /** Files */
            files: components["schemas"]["RecountedFileModel"][];
            /** Payee */
            payee: string;
            /** Times After */
            times_after: number;
            /** Times Before */
            times_before: number;
        };
        /** RecountedFileModel */
        RecountedFileModel: {
            /** File Name */
            file_name: string;
            /** Run Id */
            run_id: string;
        };
        /** RecountedMonthModel */
        RecountedMonthModel: {
            /** Currency */
            currency: string;
            /** Expense After */
            expense_after: string;
            /** Expense Before */
            expense_before: string;
            /** Income After */
            income_after: string;
            /** Income Before */
            income_before: string;
            /** Month */
            month: string;
        };
        /**
         * RecountsModel
         * @description What an update of the app counts differently, until somebody has seen it.
         */
        RecountsModel: {
            /** Recounts */
            recounts: components["schemas"]["RecountModel"][];
        };
        /** RecurringCostBaselineResponse */
        RecurringCostBaselineResponse: {
            /** As Of */
            as_of?: string | null;
            /**
             * As Of Status
             * @default current
             * @enum {string}
             */
            as_of_status: "current" | "snapshot" | "no_history" | "legacy_denomination_unavailable";
            /** Rows */
            rows: (components["schemas"]["RecurringCostBaselineRow"] | components["schemas"]["RecurringCostBaselineSnapshotRow"])[];
            snapshot?: components["schemas"]["PublicationSnapshotModel"] | null;
        };
        /** RecurringCostBaselineRow */
        RecurringCostBaselineRow: {
            /** Confidence */
            confidence: string;
            /** Cost Source */
            cost_source: string;
            /** Counterparty Or Contract */
            counterparty_or_contract: string;
            /** Currency */
            currency: string;
            /** Last Occurrence */
            last_occurrence?: string | null;
            /** Monthly Amount */
            monthly_amount: string;
        };
        /** RecurringCostBaselineSnapshotRow */
        RecurringCostBaselineSnapshotRow: {
            /** Confidence */
            confidence: string | null;
            /** Cost Source */
            cost_source: string | null;
            /** Counterparty Or Contract */
            counterparty_or_contract: string | null;
            /** Currency */
            currency: string | null;
            /** Last Occurrence */
            last_occurrence?: string | null;
            /** Monthly Amount */
            monthly_amount: string | null;
        };
        /** RequestHeaderRequest */
        RequestHeaderRequest: {
            /** Name */
            name: string;
            /** Secret Key */
            secret_key: string;
            /** Secret Name */
            secret_name: string;
        };
        /** RunIssueModel */
        RunIssueModel: {
            /** Code */
            code: string;
            /** Column */
            column?: string | null;
            /** Message */
            message: string;
            /** Row Number */
            row_number?: number | null;
        };
        /** RunModel */
        RunModel: {
            /**
             * Awaiting Reports
             * @default false
             */
            awaiting_reports: boolean;
            /** Blocked By Run Id */
            blocked_by_run_id?: string | null;
            /** Blocked Reason */
            blocked_reason?: string | null;
            /**
             * Can Bring Back
             * @default false
             */
            can_bring_back: boolean;
            /**
             * Can Take Back
             * @default false
             */
            can_take_back: boolean;
            /**
             * Changes
             * @default []
             */
            changes: components["schemas"]["ImportChangeModel"][];
            /** Context */
            context?: {
                [key: string]: unknown;
            } | null;
            /** Created At */
            created_at: string;
            /** Dataset Name */
            dataset_name: string;
            /** File Name */
            file_name: string;
            file_outcome?: components["schemas"]["FileOutcomeModel"] | null;
            /**
             * File Unreadable
             * @default false
             */
            file_unreadable: boolean;
            /** Header */
            header: string[];
            /** Issues */
            issues: components["schemas"]["RunIssueModel"][];
            /** Manifest Path */
            manifest_path: string;
            /** Passed */
            passed: boolean;
            /** Raw Path */
            raw_path: string;
            /** Recovery */
            recovery?: {
                [key: string]: unknown;
            } | null;
            /** Row Count */
            row_count: number;
            /** Run Id */
            run_id: string;
            /** Sha256 */
            sha256: string;
            /** Source Name */
            source_name: string;
            /** Status */
            status: string;
            /**
             * Taken Back
             * @default false
             */
            taken_back: boolean;
        };
        /** RunMutationResponseModel */
        RunMutationResponseModel: {
            promotion?: components["schemas"]["PromotionResultModel"] | null;
            run: components["schemas"]["RunModel"];
        };
        /** SameBookingAnswer */
        SameBookingAnswer: {
            /** Row */
            row: string;
            /** Same As */
            same_as?: string | null;
        };
        /** Scales */
        Scales: {
            /** Day */
            day: {
                [key: string]: string;
            };
            /** Month */
            month: {
                [key: string]: string;
            };
        };
        /** ScenarioCompareSetRequest */
        ScenarioCompareSetRequest: {
            /** Label */
            label?: string | null;
            /** Left Scenario Id */
            left_scenario_id: string;
            /** Right Scenario Id */
            right_scenario_id: string;
        };
        /** ScenarioCompareSetUpdateRequest */
        ScenarioCompareSetUpdateRequest: {
            /** Label */
            label: string;
        };
        /** ScheduleDispatchModel */
        ScheduleDispatchModel: {
            /** Claim Expires At */
            claim_expires_at?: string | null;
            /** Claimed At */
            claimed_at?: string | null;
            /** Claimed By Worker Id */
            claimed_by_worker_id?: string | null;
            /** Completed At */
            completed_at?: string | null;
            /** Dispatch Id */
            dispatch_id: string;
            /** Enqueued At */
            enqueued_at: string;
            /** Failure Reason */
            failure_reason?: string | null;
            /** Run Ids */
            run_ids: string[];
            /** Schedule Id */
            schedule_id: string;
            /** Started At */
            started_at?: string | null;
            /** Status */
            status: string;
            /** Target Kind */
            target_kind: string;
            /** Target Ref */
            target_ref: string;
            /** Worker Detail */
            worker_detail?: string | null;
        };
        /** ScheduleDispatchRequest */
        ScheduleDispatchRequest: {
            /** Limit */
            limit?: number | null;
            /** Schedule Id */
            schedule_id?: string | null;
        };
        /** ScheduleDispatchResponseModel */
        ScheduleDispatchResponseModel: {
            dispatch: components["schemas"]["ScheduleDispatchModel"];
        };
        /** ServiceTokenCreateRequest */
        ServiceTokenCreateRequest: {
            /** Expires At */
            expires_at?: string | null;
            role: components["schemas"]["UserRole"];
            /** Scopes */
            scopes: string[];
            /** Token Name */
            token_name: string;
        };
        /** ServiceTokenCreateResponseModel */
        ServiceTokenCreateResponseModel: {
            service_token: components["schemas"]["ServiceTokenModel"];
            /** Token Value */
            token_value: string;
        };
        /** ServiceTokenModel */
        ServiceTokenModel: {
            /** Created At */
            created_at: string;
            /** Expired */
            expired: boolean;
            /** Expires At */
            expires_at?: string | null;
            /** Last Used At */
            last_used_at?: string | null;
            /** Revoked */
            revoked: boolean;
            /** Revoked At */
            revoked_at?: string | null;
            /** Role */
            role: string;
            /** Scopes */
            scopes: string[];
            /** Token Id */
            token_id: string;
            /** Token Name */
            token_name: string;
        };
        /** ServiceTokenResponseModel */
        ServiceTokenResponseModel: {
            service_token: components["schemas"]["ServiceTokenModel"];
        };
        /** SourceAssetRequest */
        SourceAssetRequest: {
            /** Asset Type */
            asset_type: string;
            /** Column Mapping Id */
            column_mapping_id: string;
            /** Dataset Contract Id */
            dataset_contract_id: string;
            /** Description */
            description?: string | null;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Name */
            name: string;
            /** Source Asset Id */
            source_asset_id: string;
            /** Source System Id */
            source_system_id: string;
            /** Transformation Package Id */
            transformation_package_id?: string | null;
        };
        /** SourceSystemRequest */
        SourceSystemRequest: {
            /** Description */
            description?: string | null;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Name */
            name: string;
            /** Schedule Mode */
            schedule_mode: string;
            /** Source System Id */
            source_system_id: string;
            /** Source Type */
            source_type: string;
            /** Transport */
            transport: string;
        };
        /** SpendByCategoryMonthlyResponse */
        SpendByCategoryMonthlyResponse: {
            /** Rows */
            rows: components["schemas"]["SpendByCategoryMonthlyRow"][];
        };
        /** SpendByCategoryMonthlyRow */
        SpendByCategoryMonthlyRow: {
            /** Booking Month */
            booking_month: string;
            /** Category */
            category?: string | null;
            /** Counterparty Name */
            counterparty_name: string;
            /** Currency */
            currency: string;
            /** Total Expense */
            total_expense: string;
            /** Transaction Count */
            transaction_count: number;
        };
        /** SpendHeatmapResponse */
        SpendHeatmapResponse: {
            /** Cells */
            cells: string[][];
            /** Counts */
            counts: number[][];
            /** Coverage */
            coverage: string;
            /** Currencies */
            currencies?: string[];
            /** Currency */
            currency: string | null;
            /** Data Through */
            data_through: string | null;
            /** Day Labels */
            day_labels: string[];
            /** Hour Basis */
            hour_basis: string;
            /** Max Cell */
            max_cell: string;
            /** Max Untimed */
            max_untimed: string;
            /** Publications */
            publications: string[];
            /**
             * Timezone
             * @description IANA zone the hour columns, weekdays and window dates are on (HOMELAB_ANALYTICS_HOUSEHOLD_TIMEZONE).
             */
            timezone: string;
            totals: components["schemas"]["SpendHeatmapTotals"];
            /** Untimed */
            untimed: string[];
            /** Untimed Counts */
            untimed_counts: number[];
            /** Window Days */
            window_days: number;
            /** Window End */
            window_end: string | null;
            /** Window Start */
            window_start: string | null;
        };
        /** SpendHeatmapTotals */
        SpendHeatmapTotals: {
            /** Active Days */
            active_days: number;
            /** Expense */
            expense: string;
            /** Timed Count */
            timed_count: number;
            /** Timed Expense */
            timed_expense: string;
            /** Transaction Count */
            transaction_count: number;
            /** Untimed Count */
            untimed_count: number;
            /** Untimed Expense */
            untimed_expense: string;
        };
        /** SubscriptionSummaryResponse */
        SubscriptionSummaryResponse: {
            /** As Of */
            as_of?: string | null;
            /**
             * As Of Status
             * @default current
             * @enum {string}
             */
            as_of_status: "current" | "snapshot" | "no_history" | "legacy_denomination_unavailable";
            /** Currency */
            currency?: string | null;
            /** Rows */
            rows: (components["schemas"]["SubscriptionSummaryRow"] | components["schemas"]["SubscriptionSummarySnapshotRow"])[];
            snapshot?: components["schemas"]["PublicationSnapshotModel"] | null;
            /** Status */
            status?: string | null;
        };
        /** SubscriptionSummaryRow */
        SubscriptionSummaryRow: {
            /** Amount */
            amount: string;
            /** Billing Cycle */
            billing_cycle: string;
            /** Charge Id */
            charge_id?: string | null;
            /** Contract Id */
            contract_id: string;
            /** Contract Name */
            contract_name: string;
            /** Currency */
            currency: string;
            /** End Date */
            end_date?: string | null;
            /** Monthly Equivalent */
            monthly_equivalent: string;
            /** Provider */
            provider: string;
            /** Start Date */
            start_date: string;
            /** Status */
            status: string;
        };
        /** SubscriptionSummarySnapshotRow */
        SubscriptionSummarySnapshotRow: {
            /** Amount */
            amount: string | null;
            /** Billing Cycle */
            billing_cycle: string | null;
            /** Charge Id */
            charge_id?: string | null;
            /** Contract Id */
            contract_id: string | null;
            /** Contract Name */
            contract_name: string | null;
            /** Currency */
            currency: string | null;
            /** End Date */
            end_date?: string | null;
            /** Monthly Equivalent */
            monthly_equivalent: string | null;
            /** Provider */
            provider: string | null;
            /** Start Date */
            start_date: string | null;
            /** Status */
            status: string | null;
        };
        /** TariffShockRequest */
        TariffShockRequest: {
            /** Label */
            label?: string | null;
            /** Projection Months */
            projection_months?: number | null;
            /** Tariff Pct Delta */
            tariff_pct_delta: string;
            /** Utility Type */
            utility_type?: string | null;
        };
        /** TerminalCommandModel */
        TerminalCommandModel: {
            /** Description */
            description: string;
            /**
             * Group
             * @default general
             */
            group: string;
            /** Mutating */
            mutating: boolean;
            /** Name */
            name: string;
            /** Usage */
            usage: string;
        };
        /** TerminalCommandsResponseModel */
        TerminalCommandsResponseModel: {
            /** Commands */
            commands: components["schemas"]["TerminalCommandModel"][];
        };
        /** TerminalExecutionModel */
        TerminalExecutionModel: {
            /** Command Name */
            command_name: string;
            /** Exit Code */
            exit_code: number;
            /** Mutating */
            mutating: boolean;
            /** Normalized Command */
            normalized_command: string;
            /** Result */
            result: {
                [key: string]: unknown;
            };
            /** Status */
            status: string;
            /** Stderr Lines */
            stderr_lines: string[];
            /** Stdout Lines */
            stdout_lines: string[];
        };
        /** TerminalExecutionRequest */
        TerminalExecutionRequest: {
            /** Command Line */
            command_line: string;
        };
        /** TerminalExecutionResponseModel */
        TerminalExecutionResponseModel: {
            execution: components["schemas"]["TerminalExecutionModel"];
        };
        /** Totals */
        Totals: {
            /** Accounts Partly */
            accounts_partly: number;
            /** Accounts Total */
            accounts_total: number;
            /**
             * Accounts Whole
             * @description Accounts known for every day so far.
             */
            accounts_whole: number;
            /**
             * Complete
             * @description The month is over and every account knows it.
             */
            complete: boolean;
            /**
             * In
             * @description None: not known.
             */
            in: string | null;
            /** Moves */
            moves: number | null;
            /** Moves In */
            moves_in: string | null;
            /** Moves Out */
            moves_out: string | null;
            /** Net */
            net: string | null;
            /** Out */
            out: string | null;
            /** Rows */
            rows: number | null;
        };
        /** TransactionAnomaliesRecordResponse */
        TransactionAnomaliesRecordResponse: {
            /** Item Id */
            item_id: string;
            /** Rows */
            rows: components["schemas"]["TransactionAnomaliesRow"][];
        };
        /** TransactionAnomaliesResponse */
        TransactionAnomaliesResponse: {
            /** Rows */
            rows: components["schemas"]["TransactionAnomaliesRow"][];
        };
        /** TransactionAnomaliesRow */
        TransactionAnomaliesRow: {
            /** Amount */
            amount: string;
            /** Anomaly Reason */
            anomaly_reason: string;
            /** Anomaly Type */
            anomaly_type: string;
            /** Booking Date */
            booking_date: string;
            /** Counterparty Name */
            counterparty_name: string;
            /** Currency */
            currency: string;
            /** Direction */
            direction: string;
            /** Transaction Id */
            transaction_id: string;
        };
        /** TransformationAuditResponse */
        TransformationAuditResponse: {
            /** Rows */
            rows: components["schemas"]["TransformationAuditRow"][];
        };
        /** TransformationAuditRow */
        TransformationAuditRow: {
            /** Accounts Upserted */
            accounts_upserted: number;
            /** Audit Id */
            audit_id?: string | null;
            /** Completed At */
            completed_at: string;
            /** Counterparties Upserted */
            counterparties_upserted: number;
            /** Duration Ms */
            duration_ms: number;
            /** Fact Rows */
            fact_rows: number;
            /** Input Run Id */
            input_run_id?: string | null;
            /** Started At */
            started_at: string;
        };
        /** TransformationPackageRequest */
        TransformationPackageRequest: {
            /** Description */
            description?: string | null;
            /** Handler Key */
            handler_key: string;
            /** Name */
            name: string;
            /** Transformation Package Id */
            transformation_package_id: string;
            /** Version */
            version: number;
        };
        /** UiDescriptorContractModel */
        UiDescriptorContractModel: {
            /** Default Filters */
            default_filters: {
                [key: string]: string;
            };
            /** Icon */
            icon?: string | null;
            /** Key */
            key: string;
            /** Kind */
            kind: string;
            /** Nav Label */
            nav_label: string;
            /** Nav Path */
            nav_path: string;
            /** Publication Keys */
            publication_keys: string[];
            /** Renderer Hints */
            renderer_hints: {
                [key: string]: string;
            };
            /** Required Permissions */
            required_permissions: string[];
            /** Supported Renderers */
            supported_renderers: string[];
        };
        /** UiDescriptorsResponse */
        UiDescriptorsResponse: {
            /** Ui Descriptors */
            ui_descriptors: components["schemas"]["UiDescriptorContractModel"][];
        };
        /** UpcomingFixedCostsRecordResponse */
        UpcomingFixedCostsRecordResponse: {
            /** Item Id */
            item_id: string;
            /** Rows */
            rows: components["schemas"]["UpcomingFixedCostsRow"][];
        };
        /** UpcomingFixedCostsResponse */
        UpcomingFixedCostsResponse: {
            /** Rows */
            rows: components["schemas"]["UpcomingFixedCostsRow"][];
        };
        /** UpcomingFixedCostsRow */
        UpcomingFixedCostsRow: {
            /** Charge Id */
            charge_id?: string | null;
            /** Confidence */
            confidence: string;
            /** Contract Name */
            contract_name: string;
            /** Currency */
            currency: string;
            /** Expected Amount */
            expected_amount: string;
            /** Expected Date */
            expected_date: string;
            /** Frequency */
            frequency: string;
            /** Provider */
            provider: string;
        };
        /** UsageVsPriceResponse */
        UsageVsPriceResponse: {
            /** Rows */
            rows: components["schemas"]["UsageVsPriceRow"][];
            /** Utility Type */
            utility_type?: string | null;
        };
        /** UsageVsPriceRow */
        UsageVsPriceRow: {
            /** Cost Change Pct */
            cost_change_pct?: string | null;
            /** Currency */
            currency?: string | null;
            /** Dominant Driver */
            dominant_driver?: string | null;
            /** Period */
            period: string;
            /** Price Change Pct */
            price_change_pct?: string | null;
            /** Usage Change Pct */
            usage_change_pct?: string | null;
            /** Utility Type */
            utility_type: string;
        };
        /**
         * UserRole
         * @enum {string}
         */
        UserRole: "reader" | "operator" | "admin";
        /** UtilityCostSummaryResponse */
        UtilityCostSummaryResponse: {
            /** From Period */
            from_period?: string | null;
            /**
             * Granularity
             * @default month
             */
            granularity: string;
            /** Meter Id */
            meter_id?: string | null;
            /** Rows */
            rows: components["schemas"]["UtilityCostSummaryRow"][];
            /** To Period */
            to_period?: string | null;
            /** Utility Type */
            utility_type?: string | null;
        };
        /** UtilityCostSummaryRow */
        UtilityCostSummaryRow: {
            /** Bill Count */
            bill_count: number;
            /** Billed Amount */
            billed_amount: string;
            /** Coverage Status */
            coverage_status: string;
            /** Currency */
            currency?: string | null;
            /** Meter Id */
            meter_id: string;
            /** Meter Name */
            meter_name: string;
            /** Period */
            period: string;
            /** Period End */
            period_end: string;
            /** Period Start */
            period_start: string;
            /** Unit Cost */
            unit_cost?: string | null;
            /** Usage Quantity */
            usage_quantity: string;
            /** Usage Record Count */
            usage_record_count: number;
            /** Usage Unit */
            usage_unit?: string | null;
            /** Utility Type */
            utility_type: string;
        };
        /** UtilityCostTrendResponse */
        UtilityCostTrendResponse: {
            /** Rows */
            rows: components["schemas"]["UtilityCostTrendRow"][];
            /** Utility Type */
            utility_type?: string | null;
        };
        /** UtilityCostTrendRow */
        UtilityCostTrendRow: {
            /** Billing Month */
            billing_month: string;
            /** Currency */
            currency?: string | null;
            /** Meter Count */
            meter_count: number;
            /** Total Cost */
            total_cost: string;
            /** Unit Price Effective */
            unit_price_effective?: string | null;
            /** Usage Amount */
            usage_amount: string;
            /** Utility Type */
            utility_type: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Context */
            ctx?: Record<string, never>;
            /** Input */
            input?: unknown;
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /** WaitingFileModel */
        WaitingFileModel: {
            /** Bookings */
            bookings: number;
            /** File Name */
            file_name: string;
            /** Run Id */
            run_id: string;
        };
        /** WallboardDevicesModel */
        WallboardDevicesModel: {
            /** Available */
            available: boolean;
            /** Generated At */
            generated_at: string;
            /** Rooms */
            rooms: components["schemas"]["WallboardRoomModel"][];
        };
        /** WallboardEventFeedModel */
        WallboardEventFeedModel: {
            /** Events */
            events: components["schemas"]["WallboardEventModel"][];
            /** Generated At */
            generated_at: string;
            /** Since */
            since: string;
            sources: components["schemas"]["WallboardEventSourcesModel"];
        };
        /** WallboardEventModel */
        WallboardEventModel: {
            /** At */
            at: string;
            /** Detail */
            detail?: string | null;
            /** Event Id */
            event_id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "ingestion" | "proposal" | "alert";
            /** Title */
            title: string;
            /**
             * Tone
             * @enum {string}
             */
            tone: "ok" | "warn" | "accent" | "neutral";
        };
        /** WallboardEventSourcesModel */
        WallboardEventSourcesModel: {
            /** Alerts */
            alerts: boolean;
            /** Proposals */
            proposals: boolean;
            /** Runs */
            runs: boolean;
        };
        /** WallboardPowerBucketModel */
        WallboardPowerBucketModel: {
            /** Hour End */
            hour_end: string;
            /** Hour Start */
            hour_start: string;
            /** Kwh */
            kwh?: number | null;
            /** Partial */
            partial: boolean;
        };
        /** WallboardPowerMeterModel */
        WallboardPowerMeterModel: {
            /** Entity Id */
            entity_id: string;
            /** Name */
            name?: string | null;
            /** Unit */
            unit?: string | null;
        };
        /** WallboardPowerSeriesModel */
        WallboardPowerSeriesModel: {
            /** Available */
            available: boolean;
            /** Buckets */
            buckets: components["schemas"]["WallboardPowerBucketModel"][];
            /** Candidates */
            candidates: components["schemas"]["WallboardPowerMeterModel"][];
            /** Generated At */
            generated_at: string;
            meter?: components["schemas"]["WallboardPowerMeterModel"] | null;
            /**
             * Status
             * @enum {string}
             */
            status: "ok" | "no_meter" | "ambiguous" | "unavailable";
            /**
             * Timezone
             * @description IANA zone whose hour boundaries the buckets follow (HOMELAB_ANALYTICS_HOUSEHOLD_TIMEZONE).
             */
            timezone: string;
            /** Total Kwh */
            total_kwh?: number | null;
            /**
             * Unit
             * @default kWh
             * @constant
             */
            unit: "kWh";
            /** Window Hours */
            window_hours: number;
        };
        /** WallboardRoomModel */
        WallboardRoomModel: {
            /** Humidity Pct */
            humidity_pct?: number | null;
            /** Last Seen */
            last_seen?: string | null;
            /** Power W */
            power_w?: number | null;
            /** Room */
            room?: string | null;
            /** Sensor Count */
            sensor_count: number;
            /** Temperature C */
            temperature_c?: number | null;
        };
        /** WallboardServiceModel */
        WallboardServiceModel: {
            /** Cpu Pct */
            cpu_pct?: number | null;
            /** Criticality */
            criticality?: string | null;
            /** Host */
            host?: string | null;
            /** Mem Gb */
            mem_gb?: number | null;
            /** Metrics Window */
            metrics_window?: string | null;
            /** Name */
            name: string;
            /** Recorded At */
            recorded_at?: string | null;
            /** Service Id */
            service_id: string;
            /** Stale */
            stale: boolean;
            /** State */
            state?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "up" | "degraded" | "down" | "unknown";
            /** Uptime Seconds */
            uptime_seconds?: number | null;
        };
        /** WallboardServicesModel */
        WallboardServicesModel: {
            /** Available */
            available: boolean;
            /** Generated At */
            generated_at: string;
            /** Services */
            services: components["schemas"]["WallboardServiceModel"][];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    get_contract_vocabulary_adapters_contracts_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_adapter_packs_adapters_packs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_adapter_pack_adapters_packs__pack_key__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                pack_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_pack_config_adapters_packs__pack_key__config_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                pack_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    disable_pack_adapters_packs__pack_key__disable_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                pack_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    enable_pack_adapters_packs__pack_key__enable_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                pack_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_pack_health_adapters_packs__pack_key__health_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                pack_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_renderer_manifests_adapters_renderers_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_action_proposals_api_actions_proposals_get: {
        parameters: {
            query?: {
                status?: ("pending" | "approved" | "dismissed") | null;
                source_kind?: ("policy" | "assistant" | "operator" | "agent") | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActionProposalListModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_action_proposal_api_actions_proposals_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ActionProposalCreateModel"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActionProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_action_proposal_changes_api_actions_proposals_changes_get: {
        parameters: {
            query?: {
                cursor?: string | null;
                limit?: number;
                action_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProposalChangesFeedModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_action_proposal_api_actions_proposals__action_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                action_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActionProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_action_proposal_api_actions_proposals__action_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                action_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ProposalResolutionModel"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActionProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dismiss_action_proposal_api_actions_proposals__action_id__dismiss_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                action_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ProposalResolutionModel"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActionProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    review_action_proposal_api_actions_proposals__action_id__review_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                action_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActionProposalReviewModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_adapter_instance_statuses_api_adapters_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_adapter_instance_status_api_adapters__adapter_key__status_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                adapter_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_agent_tool_catalog_api_agent_catalog_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentToolCatalogModel"];
                };
            };
        };
    };
    get_agent_capability_manifest_api_agent_manifest_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_agent_principals_api_agent_principals_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentPrincipalListModel"];
                };
            };
        };
    };
    get_agent_semantic_index_api_agent_semantic_index_get: {
        parameters: {
            query?: {
                query?: string | null;
                limit?: number | null;
                cursor?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentSemanticIndexPageModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_agent_semantic_index_entry_api_agent_semantic_index__publication_key__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                publication_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentSemanticIndexEntryResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_assistant_api_assistant_answer_get: {
        parameters: {
            query: {
                question: string;
                domain?: "auto" | "finance" | "utilities" | "operations";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssistantAnswerResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_briefing_api_briefing_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MorningBriefResponseModel"];
                };
            };
        };
    };
    list_categories_api_categories_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_category_api_categories_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateCategoryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_actions_api_ha_actions_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_action_proposals_api_ha_actions_proposals_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaApprovalProposalListModel"];
                };
            };
        };
    };
    create_action_proposal_api_ha_actions_proposals_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HaApprovalProposalCreateModel"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaApprovalProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_action_proposal_api_ha_actions_proposals__action_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                action_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaApprovalProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_action_proposal_api_ha_actions_proposals__action_id__approve_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                action_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ProposalResolutionModel"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaApprovalProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dismiss_action_proposal_api_ha_actions_proposals__action_id__dismiss_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                action_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ProposalResolutionModel"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaApprovalProposalModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_actions_status_api_ha_actions_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaActionsStatusModel"];
                };
            };
        };
    };
    get_bridge_status_api_ha_bridge_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaBridgeStatusModel"];
                };
            };
        };
    };
    get_ha_entities_api_ha_entities_get: {
        parameters: {
            query?: {
                entity_class?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_ha_entity_history_api_ha_entities__entity_id__history_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: never;
            path: {
                entity_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ingest_ha_states_api_ha_ingest_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HaIngestRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_current_month_electricity_cost_api_ha_metrics_current_month_electricity_cost_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaMetricValueModel"];
                };
            };
        };
    };
    get_current_month_net_cashflow_api_ha_metrics_current_month_net_cashflow_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaMetricValueModel"];
                };
            };
        };
    };
    get_next_loan_payment_amount_api_ha_metrics_next_loan_payment_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaMetricValueModel"];
                };
            };
        };
    };
    get_mqtt_status_api_ha_mqtt_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HaMqttStatusModel"];
                };
            };
        };
    };
    get_policies_api_ha_policies_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_policy_authority_api_ha_policies_authority_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    evaluate_policies_api_ha_policies_evaluate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_policy_by_id_api_ha_policies__policy_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                policy_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_backup_freshness_api_homelab_backups_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_service_health_api_homelab_services_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_storage_risk_api_homelab_storage_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_workload_cost_7d_api_homelab_workloads_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    ingest_ha_bridge_events_api_ingest_ha_bridge_events_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HaBridgeEventsPayload"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ingest_ha_bridge_heartbeat_api_ingest_ha_bridge_heartbeat_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HaBridgeHeartbeatPayload"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ingest_ha_bridge_registry_api_ingest_ha_bridge_registry_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HaBridgeRegistryPayload"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ingest_ha_bridge_states_api_ingest_ha_bridge_states_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HaBridgeStatesPayload"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ingest_ha_bridge_statistics_api_ingest_ha_bridge_statistics_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HaBridgeStatisticsPayload"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_publication_lineage_api_lineage_publication__publication_key__get: {
        parameters: {
            query?: {
                /** @description Walk only this many of the most recent runs behind the publication. */
                run_limit?: number;
            };
            header?: never;
            path: {
                publication_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_scenarios_route_api_scenarios_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_scenario_compare_sets_route_api_scenarios_compare_sets_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_scenario_compare_set_route_api_scenarios_compare_sets_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScenarioCompareSetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_scenario_compare_set_api_scenarios_compare_sets__compare_set_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                compare_set_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_scenario_compare_set_route_api_scenarios_compare_sets__compare_set_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                compare_set_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScenarioCompareSetUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_scenario_compare_set_api_scenarios_compare_sets__compare_set_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                compare_set_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_expense_shock_api_scenarios_expense_shock_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExpenseShockRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_homelab_cost_benefit_api_scenarios_homelab_cost_benefit_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HomelabCostBenefitRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_income_change_api_scenarios_income_change_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IncomeChangeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_loan_what_if_api_scenarios_loan_what_if_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoanWhatIfRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_tariff_shock_api_scenarios_tariff_shock_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TariffShockRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_scenario_metadata_api_scenarios__scenario_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_scenario_api_scenarios__scenario_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_scenario_assumptions_api_scenarios__scenario_id__assumptions_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_income_scenario_cashflow_api_scenarios__scenario_id__cashflow_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_scenario_comparison_api_scenarios__scenario_id__comparison_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                scenario_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_wallboard_devices_api_wallboard_devices_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WallboardDevicesModel"];
                };
            };
        };
    };
    get_wallboard_events_api_wallboard_events_get: {
        parameters: {
            query?: {
                /** @description ISO-8601 lower bound; defaults to 12 hours ago. */
                since?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WallboardEventFeedModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_wallboard_power_api_wallboard_power_get: {
        parameters: {
            query?: {
                window_hours?: number;
                /** @description Energy meter entity; defaults to the house meter when it is unambiguous. */
                entity_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WallboardPowerSeriesModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_wallboard_services_api_wallboard_services_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WallboardServicesModel"];
                };
            };
        };
    };
    oidc_callback_auth_callback_get: {
        parameters: {
            query?: {
                code?: string | null;
                state?: string | null;
                error?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_oidc_login_auth_login_get: {
        parameters: {
            query?: {
                return_to?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    login_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logout_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    auth_me_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_service_tokens_auth_service_tokens_get: {
        parameters: {
            query?: {
                include_revoked?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_service_token_endpoint_auth_service_tokens_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ServiceTokenCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServiceTokenCreateResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_service_token_endpoint_auth_service_tokens__token_id__revoke_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                token_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServiceTokenResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_auth_users_auth_users_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_auth_user_auth_users_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LocalUserCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LocalUserResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_auth_user_auth_users__user_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LocalUserUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LocalUserResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_auth_user_password_auth_users__user_id__password_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                user_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LocalUserPasswordResetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LocalUserResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_category_overrides_categories_overrides_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryOverridesResponse"];
                };
            };
        };
    };
    set_category_override_endpoint_categories_overrides__counterparty_name__put: {
        parameters: {
            query: {
                category: string;
            };
            header?: never;
            path: {
                counterparty_name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryOverrideRow"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_category_override_categories_overrides__counterparty_name__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                counterparty_name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryOverrideDeleteResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_category_rules_categories_rules_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryRulesResponse"];
                };
            };
        };
    };
    create_category_rule_categories_rules_post: {
        parameters: {
            query: {
                rule_id: string;
                pattern: string;
                category: string;
                priority?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryRuleRow"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_category_rule_categories_rules__rule_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                rule_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CategoryDeleteResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_column_mappings_config_column_mappings_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_column_mapping_config_column_mappings_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ColumnMappingRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_column_mapping_config_column_mappings_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ColumnMappingPreviewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_column_mapping_config_column_mappings__column_mapping_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                column_mapping_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_column_mapping_archived_state_config_column_mappings__column_mapping_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                column_mapping_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_column_mapping_diff_config_column_mappings__column_mapping_id__diff_get: {
        parameters: {
            query: {
                other_id: string;
            };
            header?: never;
            path: {
                column_mapping_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_dataset_contracts_config_dataset_contracts_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_dataset_contract_config_dataset_contracts_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DatasetContractRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_dataset_contract_config_dataset_contracts__dataset_contract_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                dataset_contract_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_dataset_contract_archived_state_config_dataset_contracts__dataset_contract_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                dataset_contract_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_dataset_contract_diff_config_dataset_contracts__dataset_contract_id__diff_get: {
        parameters: {
            query: {
                other_id: string;
            };
            header?: never;
            path: {
                dataset_contract_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_execution_schedules_config_execution_schedules_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_execution_schedule_config_execution_schedules_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExecutionScheduleRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_execution_schedule_config_execution_schedules__schedule_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                schedule_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_execution_schedule_config_execution_schedules__schedule_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                schedule_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExecutionScheduleRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_execution_schedule_archived_state_config_execution_schedules__schedule_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                schedule_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_extension_registry_activations_config_extension_registry_activations_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_extension_registry_revisions_config_extension_registry_revisions_get: {
        parameters: {
            query?: {
                extension_registry_source_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_extension_registry_revision_config_extension_registry_revisions__extension_registry_revision_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                extension_registry_revision_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_extension_registry_sources_config_extension_registry_sources_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_extension_registry_source_config_extension_registry_sources_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExtensionRegistrySourceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_extension_registry_source_config_extension_registry_sources__extension_registry_source_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                extension_registry_source_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_extension_registry_source_config_extension_registry_sources__extension_registry_source_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                extension_registry_source_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExtensionRegistrySourceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    activate_extension_registry_source_config_extension_registry_sources__extension_registry_source_id__activate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                extension_registry_source_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExtensionRegistryActivationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_extension_registry_source_archived_state_config_extension_registry_sources__extension_registry_source_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                extension_registry_source_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_extension_registry_source_route_config_extension_registry_sources__extension_registry_source_id__sync_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                extension_registry_source_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExtensionRegistrySyncRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_ingestion_definitions_config_ingestion_definitions_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_ingestion_definition_config_ingestion_definitions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IngestionDefinitionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_ingestion_definition_config_ingestion_definitions__ingestion_definition_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ingestion_definition_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_ingestion_definition_config_ingestion_definitions__ingestion_definition_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ingestion_definition_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IngestionDefinitionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_ingestion_definition_archived_state_config_ingestion_definitions__ingestion_definition_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ingestion_definition_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_publication_definitions_config_publication_definitions_get: {
        parameters: {
            query?: {
                transformation_package_id?: string | null;
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_publication_definition_config_publication_definitions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublicationDefinitionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_publication_definition_config_publication_definitions__publication_definition_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                publication_definition_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PublicationDefinitionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_publication_definition_archived_state_config_publication_definitions__publication_definition_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                publication_definition_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_publication_keys_config_publication_keys_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_source_assets_config_source_assets_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_source_asset_config_source_assets_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SourceAssetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_source_asset_config_source_assets__source_asset_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                source_asset_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_source_asset_config_source_assets__source_asset_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                source_asset_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SourceAssetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_source_asset_archived_state_config_source_assets__source_asset_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                source_asset_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_source_systems_config_source_systems_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    create_source_system_config_source_systems_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SourceSystemRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_source_system_config_source_systems__source_system_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                source_system_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SourceSystemRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_transformation_handlers_config_transformation_handlers_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_transformation_packages_config_transformation_packages_get: {
        parameters: {
            query?: {
                include_archived?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_transformation_package_config_transformation_packages_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TransformationPackageRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_transformation_package_config_transformation_packages__transformation_package_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                transformation_package_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TransformationPackageRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_transformation_package_archived_state_config_transformation_packages__transformation_package_id__archive_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                transformation_package_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ArchivedStateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_publication_semantic_index_contracts_publication_index_get: {
        parameters: {
            query?: {
                query?: string | null;
                renderer?: string | null;
                ui_descriptor_key?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicationSemanticIndexResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_publication_semantic_index_entry_contracts_publication_index__publication_key__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                publication_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicationSemanticIndexEntryModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_publication_contracts_contracts_publications_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicationContractsResponse"];
                };
            };
        };
    };
    get_publication_contract_contracts_publications__publication_key__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                publication_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PublicationContractModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_ui_descriptors_contracts_ui_descriptors_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UiDescriptorsResponse"];
                };
            };
        };
    };
    list_auth_audit_control_auth_audit_get: {
        parameters: {
            query?: {
                event_type?: string | null;
                success?: boolean | null;
                subject_username?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_confidence_control_confidence_get: {
        parameters: {
            query?: {
                stale_only?: boolean;
                verdict?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_confidence_detail_control_confidence__publication_key__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                publication_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_decisions_control_decisions_get: {
        parameters: {
            query?: {
                decision_key?: string | null;
                subject_period?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_decision_control_decisions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DecisionCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_decision_definitions_control_decisions_definitions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_decision_subject_evidence_control_decisions_definitions__decision_key__subjects_get: {
        parameters: {
            query?: {
                period?: string | null;
            };
            header?: never;
            path: {
                decision_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    trace_decision_evidence_control_decisions_evidence_trace_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EvidenceTraceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_outcome_references_control_decisions_outcome_references_get: {
        parameters: {
            query?: {
                decision_key?: string | null;
                latest_only?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_decision_reviews_control_decisions_reviews_get: {
        parameters: {
            query?: {
                decision_key?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_decision_control_decisions__decision_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                decision_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_decision_follow_up_control_decisions__decision_id__follow_ups_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                decision_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DecisionFollowUpCreateRequest"];
            };
        };
        responses: {
            /** @description The same follow-up was already recorded. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_outcome_reference_control_decisions__decision_id__outcome_reference_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                decision_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reopen_decision_commitment_control_decisions__decision_id__reopen_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                decision_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommitmentReopenRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stop_decision_commitment_control_decisions__decision_id__stop_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                decision_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommitmentStopRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_lineage_downstream_control_lineage_downstream_get: {
        parameters: {
            query: {
                source_asset_id: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_lineage_upstream_control_lineage_upstream_get: {
        parameters: {
            query: {
                publication_key: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_operating_horizon_control_operating_horizon_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_operational_summary_control_operational_summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_pack_catalog_control_packs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PackCatalogModel"];
                };
            };
        };
    };
    list_pack_history_control_packs_history_get: {
        parameters: {
            query?: {
                pack_key?: string | null;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PackHistoryModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    apply_pack_lifecycle_change_control_packs__pack_key__actions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                pack_key: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PackActionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PackActionResultModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    plan_pack_lifecycle_change_control_packs__pack_key__plan_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                pack_key: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PackPlanRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PackPlanModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_policies_control_policies_get: {
        parameters: {
            query?: {
                source_kind?: string | null;
                enabled_only?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_policy_control_policies_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PolicyCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_policy_control_policies_preview_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PolicyPreviewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_referenceable_publications_control_policies_referenceable_publications_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_policy_control_policies__policy_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                policy_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_policy_control_policies__policy_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                policy_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_policy_control_policies__policy_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                policy_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PolicyUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_publication_audit_control_publication_audit_get: {
        parameters: {
            query?: {
                run_id?: string | null;
                publication_key?: string | null;
                summary?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_registry_summary_control_registry_summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_schedule_dispatches_control_schedule_dispatches_get: {
        parameters: {
            query?: {
                schedule_id?: string | null;
                status?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_schedule_dispatch_control_schedule_dispatches_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScheduleDispatchRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_schedule_dispatch_control_schedule_dispatches__dispatch_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                dispatch_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_schedule_dispatch_control_schedule_dispatches__dispatch_id__retry_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                dispatch_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScheduleDispatchResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_source_freshness_control_source_freshness_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_source_lineage_control_source_lineage_get: {
        parameters: {
            query?: {
                run_id?: string | null;
                target_layer?: string | null;
                target_name?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_terminal_commands_control_terminal_commands_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TerminalCommandsResponseModel"];
                };
            };
        };
    };
    execute_terminal_command_endpoint_control_terminal_execute_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TerminalExecutionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TerminalExecutionResponseModel"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TerminalExecutionResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Internal Server Error */
            500: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TerminalExecutionResponseModel"];
                };
            };
        };
    };
    list_extensions_extensions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    list_functions_functions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: string;
                    };
                };
            };
        };
    };
    ingest_account_transactions_ingest_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    ingest_account_transactions_alias_ingest_account_transactions_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    ingest_configured_csv_ingest_configured_csv_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    detect_source_upload_target_ingest_detect_source_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    dry_run_source_upload_ingest_dry_run_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    process_ingestion_definition_ingest_ingestion_definitions__ingestion_definition_id__process_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                ingestion_definition_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConfiguredIngestionProcessResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_landing_extension_landing__extension_key__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                extension_key: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    [key: string]: unknown;
                };
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    metrics_metrics_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    list_own_accounts_own_accounts_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnAccountsModel"];
                };
            };
        };
    };
    answer_own_account_own_accounts_questions__run_id___row_number__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
                row_number: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OwnAccountAnswerRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnAccountResultModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_own_account_own_accounts_questions__run_id___row_number__preview_get: {
        parameters: {
            query: {
                account_id: string;
            };
            header?: never;
            path: {
                run_id: string;
                row_number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnAccountPreviewModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    bring_back_answer_own_accounts__answer_id__bring_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                answer_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ImportChangeRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnAccountResultModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    take_back_answer_own_accounts__answer_id__take_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                answer_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ImportChangeRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OwnAccountResultModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ready_ready_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_account_balance_trend_reports_account_balance_trend_get: {
        parameters: {
            query?: {
                account_id?: string | null;
                from_month?: string | null;
                to_month?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AccountBalanceTrendResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_affordability_ratios_reports_affordability_ratios_get: {
        parameters: {
            query?: {
                /** @description YYYY-MM. Return the publication as it was published when this was the newest published month (dated snapshot), or as_of_status=no_history. */
                as_of?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AffordabilityRatiosResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_almanac_day_reports_almanac_day_get: {
        parameters: {
            query: {
                date: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlmanacDayResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlmanacUpdatingResponse"];
                };
            };
        };
    };
    get_almanac_month_reports_almanac_month_get: {
        parameters: {
            query?: {
                month?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlmanacMonthResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AlmanacUpdatingResponse"];
                };
            };
        };
    };
    get_attention_items_reports_attention_items_get: {
        parameters: {
            query?: {
                /** @description YYYY-MM. Return the publication as it was published when this was the newest published month (dated snapshot), or as_of_status=no_history. */
                as_of?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AttentionItemsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_battery_plan_outcome_reports_battery_plan_outcome_get: {
        parameters: {
            query?: {
                decision_month?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatteryPlanOutcomeResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_budget_envelopes_reports_budget_envelopes_get: {
        parameters: {
            query?: {
                budget_name?: string | null;
                category_id?: string | null;
                period_label?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BudgetEnvelopeDriftResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_budget_progress_reports_budget_progress_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BudgetProgressResponse"];
                };
            };
        };
    };
    get_budget_variance_reports_budget_variance_get: {
        parameters: {
            query?: {
                budget_name?: string | null;
                category_id?: string | null;
                period_label?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BudgetVarianceResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_cashflow_map_reports_cashflow_map_get: {
        parameters: {
            query?: {
                month?: string | null;
                include_transfers?: boolean;
                currency?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CashflowMapResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_contract_price_current_reports_contract_prices_get: {
        parameters: {
            query?: {
                contract_type?: string | null;
                status?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContractPriceCurrentResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_contract_renewal_watchlist_reports_contract_renewal_watchlist_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContractRenewalWatchlistResponse"];
                };
            };
        };
    };
    get_contract_renewal_watchlist_record_reports_contract_renewal_watchlist_records__item_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContractRenewalWatchlistRecordResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_contract_review_candidates_reports_contract_review_candidates_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContractReviewCandidatesResponse"];
                };
            };
        };
    };
    get_contract_review_candidate_record_reports_contract_review_candidates_records__item_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContractReviewCandidatesRecordResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_cost_trend_reports_cost_trend_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CostTrendResponse"];
                };
            };
        };
    };
    get_current_dimension_report_reports_current_dimensions__dimension_name__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                dimension_name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentDimensionResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_domain_cards_reports_domain_cards_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DomainCardsResponse"];
                };
            };
        };
    };
    get_electricity_price_current_reports_electricity_prices_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ElectricityPriceCurrentResponse"];
                };
            };
        };
    };
    get_homelab_roi_reports_homelab_roi_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HomelabRoiResponse"];
                };
            };
        };
    };
    get_household_cost_model_reports_household_cost_model_get: {
        parameters: {
            query?: {
                period_label?: string | null;
                cost_type?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HouseholdCostModelResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_household_overview_reports_household_overview_get: {
        parameters: {
            query?: {
                /** @description YYYY-MM. Return the publication as it was published when this was the newest published month (dated snapshot), or as_of_status=no_history. */
                as_of?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HouseholdOverviewResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_loan_overview_reports_loan_overview_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoanOverviewResponse"];
                };
            };
        };
    };
    get_loan_schedule_reports_loan_schedule__loan_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                loan_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoanScheduleResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_loan_variance_reports_loan_variance_get: {
        parameters: {
            query?: {
                loan_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LoanVarianceResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_monthly_cashflow_reports_monthly_cashflow_get: {
        parameters: {
            query?: {
                from_month?: string | null;
                to_month?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonthlyCashflowResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_monthly_cashflow_by_counterparty_reports_monthly_cashflow_by_counterparty_get: {
        parameters: {
            query?: {
                from_month?: string | null;
                to_month?: string | null;
                counterparty?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonthlyCashflowByCounterpartyResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_operating_baseline_reports_operating_baseline_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperatingBaselineResponse"];
                };
            };
        };
    };
    get_recent_changes_reports_recent_changes_get: {
        parameters: {
            query?: {
                /** @description YYYY-MM. Return the publication as it was published when this was the newest published month (dated snapshot), or as_of_status=no_history. */
                as_of?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecentChangesResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_recent_large_transactions_reports_recent_large_transactions_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecentLargeTransactionsResponse"];
                };
            };
        };
    };
    get_recurring_cost_baseline_reports_recurring_cost_baseline_get: {
        parameters: {
            query?: {
                /** @description YYYY-MM. Return the publication as it was published when this was the newest published month (dated snapshot), or as_of_status=no_history. */
                as_of?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecurringCostBaselineResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_spend_by_category_monthly_reports_spend_by_category_monthly_get: {
        parameters: {
            query?: {
                from_month?: string | null;
                to_month?: string | null;
                counterparty?: string | null;
                category?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SpendByCategoryMonthlyResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_spend_heatmap_reports_spend_heatmap_get: {
        parameters: {
            query?: {
                window?: number;
                as_of?: string | null;
                currency?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SpendHeatmapResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_subscription_summary_reports_subscription_summary_get: {
        parameters: {
            query?: {
                status?: string | null;
                currency?: string | null;
                /** @description YYYY-MM. Return the publication as it was published when this was the newest published month (dated snapshot), or as_of_status=no_history. */
                as_of?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubscriptionSummaryResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_transaction_anomalies_reports_transaction_anomalies_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TransactionAnomaliesResponse"];
                };
            };
        };
    };
    get_transaction_anomaly_record_reports_transaction_anomalies_records__item_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TransactionAnomaliesRecordResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_upcoming_fixed_costs_reports_upcoming_fixed_costs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UpcomingFixedCostsResponse"];
                };
            };
        };
    };
    get_upcoming_fixed_cost_record_reports_upcoming_fixed_costs_records__item_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UpcomingFixedCostsRecordResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_usage_vs_price_reports_usage_vs_price_get: {
        parameters: {
            query?: {
                utility_type?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UsageVsPriceResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_utility_cost_summary_reports_utility_cost_summary_get: {
        parameters: {
            query?: {
                utility_type?: string | null;
                meter_id?: string | null;
                from_period?: string | null;
                to_period?: string | null;
                granularity?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UtilityCostSummaryResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_utility_cost_trend_reports_utility_cost_trend_get: {
        parameters: {
            query?: {
                utility_type?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UtilityCostTrendResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_reporting_extension_reports__extension_key__get: {
        parameters: {
            query?: {
                run_id?: string | null;
            };
            header?: never;
            path: {
                extension_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExtensionReportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_runs_runs_get: {
        parameters: {
            query?: {
                dataset?: string | null;
                status?: string | null;
                from_date?: string | null;
                to_date?: string | null;
                limit?: number;
                offset?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_import_changes_runs_changes_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportHistoryModel"];
                };
            };
        };
    };
    list_open_overlaps_runs_overlaps_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OpenOverlapsModel"];
                };
            };
        };
    };
    list_recounts_runs_recounts_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecountsModel"];
                };
            };
        };
    };
    mark_recount_seen_runs_recounts__recount_id__seen_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                recount_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_run_runs__run_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_bring_back_runs__run_id__bring_back_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportChangePreviewModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    bring_back_import_runs__run_id__bring_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ImportChangeRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportChangeResultModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    show_overlap_runs__run_id__overlap_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OverlapModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_overlap_runs__run_id__overlap_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OverlapAnswerRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OverlapResultModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_run_runs__run_id__retry_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RunMutationResponseModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_take_back_runs__run_id__take_back_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportChangePreviewModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    take_back_import_runs__run_id__take_back_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ImportChangeRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportChangeResultModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_sources_sources_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    get_transformation_audit_transformation_audit_get: {
        parameters: {
            query?: {
                run_id?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TransformationAuditResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_transformation_extension_transformations__extension_key__get: {
        parameters: {
            query?: {
                run_id?: string | null;
            };
            header?: never;
            path: {
                extension_key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}

