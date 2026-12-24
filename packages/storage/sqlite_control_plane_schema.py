from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

from packages.storage.ingestion_catalog import (
    _BUILTIN_PUBLICATION_DEFINITIONS,
    _BUILTIN_TRANSFORMATION_PACKAGES,
)


def initialize_sqlite_control_plane_schema(connection: sqlite3.Connection) -> None:
    """Bootstrap SQLite control-plane schema for local/dev convenience.

    SQLite is retained as a best-effort fallback and is not the canonical
    control-plane schema evolution target.
    """
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS source_systems (
            source_system_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            transport TEXT NOT NULL,
            schedule_mode TEXT NOT NULL,
            description TEXT,
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dataset_contracts (
            dataset_contract_id TEXT PRIMARY KEY,
            dataset_name TEXT NOT NULL,
            version INTEGER NOT NULL,
            allow_extra_columns INTEGER NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0,
            columns_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS column_mappings (
            column_mapping_id TEXT PRIMARY KEY,
            source_system_id TEXT NOT NULL,
            dataset_contract_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0,
            rules_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (source_system_id) REFERENCES source_systems (source_system_id),
            FOREIGN KEY (dataset_contract_id) REFERENCES dataset_contracts (dataset_contract_id)
        );

        CREATE TABLE IF NOT EXISTS transformation_packages (
            transformation_package_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            handler_key TEXT NOT NULL,
            version INTEGER NOT NULL,
            description TEXT,
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS publication_definitions (
            publication_definition_id TEXT PRIMARY KEY,
            transformation_package_id TEXT NOT NULL,
            publication_key TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (transformation_package_id) REFERENCES transformation_packages (transformation_package_id)
        );

        CREATE TABLE IF NOT EXISTS source_assets (
            source_asset_id TEXT PRIMARY KEY,
            source_system_id TEXT NOT NULL,
            dataset_contract_id TEXT NOT NULL,
            column_mapping_id TEXT NOT NULL,
            transformation_package_id TEXT,
            name TEXT NOT NULL,
            asset_type TEXT NOT NULL,
            description TEXT,
            enabled INTEGER NOT NULL DEFAULT 1,
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (source_system_id) REFERENCES source_systems (source_system_id),
            FOREIGN KEY (dataset_contract_id) REFERENCES dataset_contracts (dataset_contract_id),
            FOREIGN KEY (column_mapping_id) REFERENCES column_mappings (column_mapping_id),
            FOREIGN KEY (transformation_package_id) REFERENCES transformation_packages (transformation_package_id)
        );

        CREATE TABLE IF NOT EXISTS source_freshness_configs (
            source_asset_id TEXT PRIMARY KEY,
            acquisition_mode TEXT NOT NULL,
            expected_frequency TEXT NOT NULL,
            coverage_kind TEXT NOT NULL,
            due_day_of_month INTEGER,
            expected_window_days INTEGER NOT NULL,
            freshness_sla_days INTEGER NOT NULL,
            sensitivity_class TEXT NOT NULL,
            reminder_channel TEXT NOT NULL,
            requires_human_action INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (source_asset_id) REFERENCES source_assets (source_asset_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reference_facts (
            fact_id TEXT PRIMARY KEY,
            entity_type TEXT NOT NULL,
            entity_key TEXT NOT NULL,
            attribute TEXT NOT NULL,
            value TEXT NOT NULL,
            effective_from TEXT NOT NULL,
            effective_to TEXT,
            source TEXT NOT NULL,
            created_by TEXT NOT NULL,
            note TEXT,
            created_at TEXT NOT NULL,
            closed_by TEXT,
            closed_at TEXT,
            UNIQUE (entity_type, entity_key, attribute, effective_from)
        );

        CREATE INDEX IF NOT EXISTS idx_reference_facts_entity_version
            ON reference_facts (entity_type, entity_key, attribute, effective_from);

        CREATE TABLE IF NOT EXISTS ingestion_definitions (
            ingestion_definition_id TEXT PRIMARY KEY,
            source_asset_id TEXT NOT NULL,
            transport TEXT NOT NULL,
            schedule_mode TEXT NOT NULL,
            source_path TEXT NOT NULL,
            file_pattern TEXT NOT NULL,
            processed_path TEXT,
            failed_path TEXT,
            poll_interval_seconds INTEGER,
            request_url TEXT,
            request_method TEXT,
            request_headers_json TEXT,
            request_timeout_seconds INTEGER,
            response_format TEXT,
            output_file_name TEXT,
            enabled INTEGER NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0,
            source_name TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (source_asset_id) REFERENCES source_assets (source_asset_id)
        );

        CREATE TABLE IF NOT EXISTS extension_registry_sources (
            extension_registry_source_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            source_kind TEXT NOT NULL,
            location TEXT NOT NULL,
            desired_ref TEXT,
            subdirectory TEXT,
            auth_secret_name TEXT,
            auth_secret_key TEXT,
            enabled INTEGER NOT NULL DEFAULT 1,
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS extension_registry_revisions (
            extension_registry_revision_id TEXT PRIMARY KEY,
            extension_registry_source_id TEXT NOT NULL,
            resolved_ref TEXT,
            runtime_path TEXT,
            manifest_path TEXT,
            manifest_digest TEXT,
            manifest_version INTEGER,
            content_fingerprint TEXT,
            import_paths_json TEXT NOT NULL DEFAULT '[]',
            extension_modules_json TEXT NOT NULL DEFAULT '[]',
            function_modules_json TEXT NOT NULL DEFAULT '[]',
            minimum_platform_version TEXT,
            sync_status TEXT NOT NULL,
            validation_error TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (extension_registry_source_id) REFERENCES extension_registry_sources (extension_registry_source_id)
        );

        CREATE TABLE IF NOT EXISTS extension_registry_activations (
            extension_registry_source_id TEXT PRIMARY KEY,
            extension_registry_revision_id TEXT NOT NULL,
            activated_at TEXT NOT NULL,
            FOREIGN KEY (extension_registry_source_id) REFERENCES extension_registry_sources (extension_registry_source_id),
            FOREIGN KEY (extension_registry_revision_id) REFERENCES extension_registry_revisions (extension_registry_revision_id)
        );

        CREATE TABLE IF NOT EXISTS execution_schedules (
            schedule_id TEXT PRIMARY KEY,
            target_kind TEXT NOT NULL,
            target_ref TEXT NOT NULL,
            cron_expression TEXT NOT NULL,
            timezone TEXT NOT NULL,
            enabled INTEGER NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0,
            max_concurrency INTEGER NOT NULL,
            next_due_at TEXT,
            last_enqueued_at TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS schedule_dispatches (
            dispatch_id TEXT PRIMARY KEY,
            schedule_id TEXT NOT NULL,
            target_kind TEXT NOT NULL,
            target_ref TEXT NOT NULL,
            enqueued_at TEXT NOT NULL,
            status TEXT NOT NULL,
            started_at TEXT,
            completed_at TEXT,
            run_ids_json TEXT NOT NULL DEFAULT '[]',
            failure_reason TEXT,
            worker_detail TEXT,
            claimed_by_worker_id TEXT,
            claimed_at TEXT,
            claim_expires_at TEXT,
            FOREIGN KEY (schedule_id) REFERENCES execution_schedules (schedule_id)
        );

        CREATE TABLE IF NOT EXISTS worker_heartbeats (
            worker_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            active_dispatch_id TEXT,
            detail TEXT,
            observed_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS source_lineage (
            lineage_id TEXT PRIMARY KEY,
            input_run_id TEXT,
            target_layer TEXT NOT NULL,
            target_name TEXT NOT NULL,
            target_kind TEXT NOT NULL,
            row_count INTEGER,
            source_system TEXT,
            source_run_id TEXT,
            recorded_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS publication_audit (
            publication_audit_id TEXT PRIMARY KEY,
            run_id TEXT,
            publication_key TEXT NOT NULL,
            relation_name TEXT NOT NULL,
            status TEXT NOT NULL,
            published_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS publication_confidence_snapshot (
            snapshot_id TEXT PRIMARY KEY,
            publication_key TEXT NOT NULL,
            assessed_at TEXT NOT NULL,
            freshness_state TEXT NOT NULL,
            completeness_pct INTEGER NOT NULL,
            quality_flags TEXT,
            confidence_verdict TEXT NOT NULL,
            contributing_run_ids TEXT,
            source_freshness_states TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_publication_confidence_publication_key_assessed
            ON publication_confidence_snapshot (publication_key, assessed_at DESC);

        CREATE TABLE IF NOT EXISTS policy_definitions (
            policy_id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            description TEXT,
            policy_kind TEXT NOT NULL,
            rule_schema_version TEXT NOT NULL DEFAULT '1.0',
            rule_document TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            source_kind TEXT NOT NULL DEFAULT 'operator',
            creator TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_policy_definitions_enabled_source_kind
            ON policy_definitions (enabled, source_kind);

        CREATE TABLE IF NOT EXISTS decision_records (
            decision_id TEXT PRIMARY KEY,
            decision_key TEXT NOT NULL,
            decision_version TEXT NOT NULL,
            subject_publication_key TEXT NOT NULL,
            subject_schema_version TEXT NOT NULL,
            subject_period TEXT NOT NULL,
            subject_row_ref TEXT NOT NULL,
            subject_verdict TEXT NOT NULL,
            lineage_reference TEXT NOT NULL,
            evidence_snapshot TEXT NOT NULL,
            outcome TEXT NOT NULL,
            is_non_decision INTEGER NOT NULL,
            rationale TEXT NOT NULL,
            evidence_gaps_acknowledged TEXT NOT NULL,
            uncertainty TEXT,
            actor TEXT NOT NULL,
            actor_role TEXT,
            actor_auth_provider TEXT NOT NULL,
            actor_authenticated INTEGER NOT NULL,
            follow_up_due_on TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_decision_records_key_period
            ON decision_records (decision_key, subject_period);

        CREATE TABLE IF NOT EXISTS decision_follow_ups (
            follow_up_id TEXT PRIMARY KEY,
            decision_id TEXT NOT NULL REFERENCES decision_records (decision_id),
            observed_at TEXT NOT NULL,
            observation_period TEXT,
            realized_result TEXT NOT NULL,
            realized_value_eur TEXT,
            realized_value_status TEXT,
            evidence_effect TEXT NOT NULL,
            notes TEXT,
            actor TEXT NOT NULL,
            actor_role TEXT,
            actor_auth_provider TEXT NOT NULL,
            actor_authenticated INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_decision_follow_ups_decision
            ON decision_follow_ups (decision_id, observed_at);

        CREATE TABLE IF NOT EXISTS decision_commitments (
            decision_id TEXT PRIMARY KEY REFERENCES decision_records (decision_id),
            purpose TEXT NOT NULL,
            owner_role TEXT NOT NULL,
            owner_principal TEXT,
            owner_verified INTEGER NOT NULL,
            baseline TEXT NOT NULL,
            success_measure TEXT NOT NULL,
            observation_window_start TEXT NOT NULL,
            observation_window_end TEXT NOT NULL,
            next_review_due_on TEXT NOT NULL,
            review_cadence_days INTEGER NOT NULL,
            review_triggers TEXT NOT NULL,
            stop_conditions TEXT NOT NULL,
            stop_conditions_met TEXT NOT NULL,
            evidence_fingerprint TEXT NOT NULL,
            evidence_components TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS decision_lifecycle_events (
            event_id TEXT PRIMARY KEY,
            decision_id TEXT NOT NULL REFERENCES decision_records (decision_id),
            event_kind TEXT NOT NULL,
            dedupe_key TEXT NOT NULL UNIQUE,
            reason_code TEXT NOT NULL,
            reason TEXT NOT NULL,
            details TEXT NOT NULL,
            actor TEXT NOT NULL,
            actor_role TEXT,
            actor_auth_provider TEXT NOT NULL,
            actor_authenticated INTEGER NOT NULL,
            occurred_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_decision_lifecycle_events_decision
            ON decision_lifecycle_events (decision_id, occurred_at);

        CREATE TABLE IF NOT EXISTS assessment_outcome_revisions (
            event_id TEXT PRIMARY KEY,
            assessment_key TEXT NOT NULL,
            period TEXT NOT NULL,
            revision INTEGER NOT NULL,
            supersedes TEXT,
            content_fingerprint TEXT NOT NULL,
            envelope TEXT NOT NULL,
            recorded_at TEXT NOT NULL,
            UNIQUE (assessment_key, period, revision)
        );

        CREATE TABLE IF NOT EXISTS assessment_source_checks (
            assessment_key TEXT NOT NULL,
            period TEXT NOT NULL,
            state TEXT NOT NULL,
            reason_codes TEXT NOT NULL,
            since TEXT NOT NULL,
            assessed_at TEXT,
            source_last_period_end TEXT,
            checked_at TEXT NOT NULL,
            PRIMARY KEY (assessment_key, period)
        );

        CREATE TABLE IF NOT EXISTS pack_installations (
            pack_key TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            pack_kind TEXT NOT NULL,
            trust_level TEXT NOT NULL,
            installed_version TEXT NOT NULL,
            previous_version TEXT,
            pinned_version TEXT,
            enabled INTEGER NOT NULL,
            extension_registry_source_id TEXT NOT NULL,
            extension_registry_revision_id TEXT NOT NULL,
            entry_digest TEXT NOT NULL,
            previous_entry_digest TEXT,
            available_versions TEXT NOT NULL,
            compatibility_snapshot TEXT NOT NULL,
            installed_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS pack_lifecycle_events (
            event_id TEXT PRIMARY KEY,
            pack_key TEXT NOT NULL,
            action TEXT NOT NULL,
            outcome TEXT NOT NULL,
            from_version TEXT,
            to_version TEXT,
            reason TEXT NOT NULL,
            extension_registry_source_id TEXT,
            extension_registry_revision_id TEXT,
            entry_digest TEXT,
            compatibility_snapshot TEXT NOT NULL,
            plan TEXT NOT NULL,
            actor TEXT NOT NULL,
            actor_role TEXT,
            actor_auth_provider TEXT NOT NULL,
            actor_authenticated INTEGER NOT NULL,
            occurred_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_pack_lifecycle_events_pack
            ON pack_lifecycle_events (pack_key, occurred_at);

        CREATE TABLE IF NOT EXISTS action_proposals (
            action_id TEXT PRIMARY KEY,
            policy_id TEXT NOT NULL,
            policy_name TEXT NOT NULL,
            verdict TEXT NOT NULL,
            value TEXT,
            notification_id TEXT NOT NULL,
            adapter TEXT NOT NULL,
            source_kind TEXT NOT NULL,
            source_key TEXT,
            source_summary TEXT,
            created_by TEXT,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            approved_at TEXT,
            dismissed_at TEXT,
            metadata_json TEXT NOT NULL,
            provenance_publication_keys_json TEXT,
            provenance_confidence_verdict TEXT,
            provenance_freshness_state TEXT,
            provenance_assessed_at TEXT,
            provenance_trust_source TEXT,
            resolved_by TEXT,
            resolution_reason TEXT,
            idempotency_key TEXT UNIQUE,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_action_proposals_status_created
            ON action_proposals (status, created_at);

        CREATE TABLE IF NOT EXISTS action_proposal_events (
            event_id TEXT PRIMARY KEY,
            action_id TEXT NOT NULL REFERENCES action_proposals (action_id),
            sequence INTEGER NOT NULL,
            kind TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            actor TEXT,
            actor_auth_provider TEXT,
            reason TEXT,
            feed_position INTEGER,
            UNIQUE (action_id, sequence)
        );

        CREATE TABLE IF NOT EXISTS local_users (
            user_id TEXT PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            enabled INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            last_login_at TEXT
        );

        CREATE TABLE IF NOT EXISTS auth_audit_events (
            event_id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            success INTEGER NOT NULL,
            actor_user_id TEXT,
            actor_username TEXT,
            subject_user_id TEXT,
            subject_username TEXT,
            remote_addr TEXT,
            user_agent TEXT,
            detail TEXT,
            occurred_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS service_tokens (
            token_id TEXT PRIMARY KEY,
            token_name TEXT NOT NULL,
            token_secret_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            scopes_json TEXT NOT NULL,
            expires_at TEXT,
            created_at TEXT NOT NULL,
            last_used_at TEXT,
            revoked_at TEXT
        );
        """
    )
    _ensure_dataset_contract_columns(connection)
    _ensure_column_mapping_columns(connection)
    _ensure_source_system_columns(connection)
    _ensure_transformation_package_columns(connection)
    _ensure_publication_definition_columns(connection)
    _ensure_source_asset_columns(connection)
    _ensure_ingestion_definition_columns(connection)
    _ensure_execution_schedule_columns(connection)
    _ensure_schedule_dispatch_columns(connection)
    _ensure_worker_heartbeat_table(connection)
    _ensure_action_proposal_changes_feed(connection)
    _ensure_decision_follow_up_attribution_columns(connection)
    _ensure_decision_record_retrospective_columns(connection)
    _ensure_decision_recording_order_columns(connection)
    _ensure_follow_up_correction_columns(connection)
    _ensure_decision_work_ref_column(connection)
    _seed_builtin_transformation_packages(connection)


def _ensure_source_system_columns(connection: sqlite3.Connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(source_systems)").fetchall()}
    if "enabled" in columns:
        return
    connection.execute(
        "ALTER TABLE source_systems ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1"
    )


def _ensure_dataset_contract_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(dataset_contracts)").fetchall()
    }
    if "archived" not in columns:
        connection.execute(
            "ALTER TABLE dataset_contracts ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_column_mapping_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(column_mappings)").fetchall()
    }
    if "archived" not in columns:
        connection.execute(
            "ALTER TABLE column_mappings ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_ingestion_definition_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(ingestion_definitions)").fetchall()
    }
    required_columns = {
        "request_url": "TEXT",
        "request_method": "TEXT",
        "request_headers_json": "TEXT",
        "request_timeout_seconds": "INTEGER",
        "response_format": "TEXT",
        "output_file_name": "TEXT",
    }
    for column_name, column_type in required_columns.items():
        if column_name in columns:
            continue
        connection.execute(
            f"ALTER TABLE ingestion_definitions ADD COLUMN {column_name} {column_type}"
        )
    if "archived" not in columns:
        connection.execute(
            "ALTER TABLE ingestion_definitions ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_source_asset_columns(connection: sqlite3.Connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(source_assets)").fetchall()}
    if "transformation_package_id" not in columns:
        connection.execute(
            "ALTER TABLE source_assets ADD COLUMN transformation_package_id TEXT"
        )
    if "enabled" not in columns:
        connection.execute(
            "ALTER TABLE source_assets ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1"
        )
    if "archived" not in columns:
        connection.execute(
            "ALTER TABLE source_assets ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_transformation_package_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(transformation_packages)").fetchall()
    }
    if "archived" not in columns:
        connection.execute(
            "ALTER TABLE transformation_packages ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_publication_definition_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(publication_definitions)").fetchall()
    }
    if "archived" not in columns:
        connection.execute(
            "ALTER TABLE publication_definitions ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_execution_schedule_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(execution_schedules)").fetchall()
    }
    if "archived" not in columns:
        connection.execute(
            "ALTER TABLE execution_schedules ADD COLUMN archived INTEGER NOT NULL DEFAULT 0"
        )


def _ensure_schedule_dispatch_columns(connection: sqlite3.Connection) -> None:
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(schedule_dispatches)").fetchall()
    }
    if "started_at" not in columns:
        connection.execute("ALTER TABLE schedule_dispatches ADD COLUMN started_at TEXT")
    if "run_ids_json" not in columns:
        connection.execute(
            "ALTER TABLE schedule_dispatches ADD COLUMN run_ids_json TEXT NOT NULL DEFAULT '[]'"
        )
    if "failure_reason" not in columns:
        connection.execute(
            "ALTER TABLE schedule_dispatches ADD COLUMN failure_reason TEXT"
        )
    if "worker_detail" not in columns:
        connection.execute("ALTER TABLE schedule_dispatches ADD COLUMN worker_detail TEXT")
    if "claimed_by_worker_id" not in columns:
        connection.execute(
            "ALTER TABLE schedule_dispatches ADD COLUMN claimed_by_worker_id TEXT"
        )
    if "claimed_at" not in columns:
        connection.execute("ALTER TABLE schedule_dispatches ADD COLUMN claimed_at TEXT")
    if "claim_expires_at" not in columns:
        connection.execute(
            "ALTER TABLE schedule_dispatches ADD COLUMN claim_expires_at TEXT"
        )


def _ensure_action_proposal_changes_feed(connection: sqlite3.Connection) -> None:
    """Mirror migration 0013_action_proposal_changes_feed on existing databases."""
    columns = {
        row[1] for row in connection.execute("PRAGMA table_info(action_proposal_events)")
    }
    if "feed_position" not in columns:
        connection.execute("ALTER TABLE action_proposal_events ADD COLUMN feed_position INTEGER")
    connection.execute(
        """
        UPDATE action_proposal_events
        SET feed_position = (
            SELECT ordered.position
            FROM (
                SELECT
                    event_id,
                    ROW_NUMBER() OVER (ORDER BY occurred_at, action_id, sequence) AS position
                FROM action_proposal_events
            ) AS ordered
            WHERE ordered.event_id = action_proposal_events.event_id
        )
        WHERE feed_position IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM action_proposal_events WHERE feed_position IS NOT NULL
          )
        """
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_action_proposal_events_feed_position"
        " ON action_proposal_events (feed_position)"
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS action_proposal_feed_counter (
            counter_key TEXT PRIMARY KEY,
            last_position INTEGER NOT NULL
        )
        """
    )
    connection.execute(
        """
        INSERT INTO action_proposal_feed_counter (counter_key, last_position)
        SELECT 'action_proposal_events', COALESCE(MAX(feed_position), 0)
        FROM action_proposal_events
        WHERE 1
        ON CONFLICT (counter_key) DO NOTHING
        """
    )


def _ensure_decision_follow_up_attribution_columns(connection: sqlite3.Connection) -> None:
    """Mirror migration 0014_decision_follow_up_attribution on existing databases."""
    columns = {row[1] for row in connection.execute("PRAGMA table_info(decision_follow_ups)")}
    for column_name, column_type in (
        ("estimated_baseline_eur", "TEXT"),
        ("estimated_baseline_basis", "TEXT"),
        ("attribution_hypothesis", "TEXT"),
        ("confounders", "TEXT NOT NULL DEFAULT '[]'"),
        ("attribution_uncertainty", "TEXT"),
        ("missing_evidence", "TEXT NOT NULL DEFAULT '[]'"),
        ("attention_minutes", "INTEGER"),
    ):
        if column_name not in columns:
            connection.execute(
                f"ALTER TABLE decision_follow_ups ADD COLUMN {column_name} {column_type}"
            )



def _ensure_decision_record_retrospective_columns(connection: sqlite3.Connection) -> None:
    """Mirror migration 0015_decision_record_decided_at on existing databases."""
    columns = {row[1] for row in connection.execute("PRAGMA table_info(decision_records)")}
    for column_name in ("decided_at", "retrospective_basis"):
        if column_name not in columns:
            connection.execute(f"ALTER TABLE decision_records ADD COLUMN {column_name} TEXT")


def _ensure_decision_recording_order_columns(connection: sqlite3.Connection) -> None:
    """Mirror migration 0018_decision_recording_order on existing databases."""
    for table in ("decision_follow_ups", "decision_lifecycle_events"):
        columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        if "recorded_seq" not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN recorded_seq INTEGER")


def _ensure_follow_up_correction_columns(connection: sqlite3.Connection) -> None:
    """Mirror migration 0020_follow_up_corrections on existing databases."""
    columns = {row[1] for row in connection.execute("PRAGMA table_info(decision_follow_ups)")}
    for column in ("dedupe_key", "corrects_follow_up_id"):
        if column not in columns:
            connection.execute(f"ALTER TABLE decision_follow_ups ADD COLUMN {column} TEXT")
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_decision_follow_ups_dedupe"
        " ON decision_follow_ups (decision_id, dedupe_key)"
    )
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_decision_follow_ups_corrects"
        " ON decision_follow_ups (corrects_follow_up_id)"
    )


def _ensure_decision_work_ref_column(connection: sqlite3.Connection) -> None:
    """Mirror migration 0021_decision_work_ref on existing databases."""
    columns = {row[1] for row in connection.execute("PRAGMA table_info(decision_records)")}
    if "work_ref" not in columns:
        connection.execute("ALTER TABLE decision_records ADD COLUMN work_ref TEXT")


def _ensure_worker_heartbeat_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS worker_heartbeats (
            worker_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            active_dispatch_id TEXT,
            detail TEXT,
            observed_at TEXT NOT NULL
        )
        """
    )


def _seed_builtin_transformation_packages(connection: sqlite3.Connection) -> None:
    now = datetime.now(UTC).isoformat()
    for package in _BUILTIN_TRANSFORMATION_PACKAGES:
        connection.execute(
            """
            INSERT OR IGNORE INTO transformation_packages (
                transformation_package_id,
                name,
                handler_key,
                version,
                description,
                archived,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                package.transformation_package_id,
                package.name,
                package.handler_key,
                package.version,
                package.description,
                int(package.archived),
                now,
            ),
        )
    for publication in _BUILTIN_PUBLICATION_DEFINITIONS:
        connection.execute(
            """
            INSERT OR IGNORE INTO publication_definitions (
                publication_definition_id,
                transformation_package_id,
                publication_key,
                name,
                description,
                archived,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                publication.publication_definition_id,
                publication.transformation_package_id,
                publication.publication_key,
                publication.name,
                publication.description,
                int(publication.archived),
                now,
            ),
        )
