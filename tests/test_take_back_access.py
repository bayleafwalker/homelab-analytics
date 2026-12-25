"""Who may take back an import, whose name is kept, and where the mark shows."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from packages.pipelines.transformation_service import TransformationService
from packages.platform.auth.contracts import UserRole
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.postgres_reporting import PostgresReportingStore
from packages.storage.run_metadata import RunMetadataRepository
from tests.postgres_test_support import running_postgres_container
from tests.take_back_support import _HISTORY, _VARIES, Household, csv
from tests.test_api_auth import _build_client, _csrf_headers

JANUARY = csv(("2026-01-03", "Joint", "Grocer", "-40.00"), ("2026-01-05", "Joint", "Employer", "900"))
FEBRUARY = csv(("2026-02-02", "Joint", "Power", "-80.00"), ("2026-01-05", "Joint", "Employer", "900"))


def test_the_signed_in_name_is_kept_and_a_reader_may_only_look(tmp_path: Path) -> None:
    client = _build_client(
        str(tmp_path),
        transformation_service=TransformationService(
            DuckDBStore.memory(), run_metadata_store=RunMetadataRepository(tmp_path / "runs.db")
        ),
        users=(("ada", "ada-password", UserRole.ADMIN), ("rea", "rea-password", UserRole.READER)),
    )
    client.post("/auth/login", json={"username": "ada", "password": "ada-password"})
    headers = _csrf_headers(client)
    token = client.post(
        "/auth/service-tokens",
        json={"token_name": "sync", "role": "operator", "scopes": ["runs:read", "ingest:write"]},
        headers=headers,
    ).json()["token_value"]
    bearer = {"authorization": f"Bearer {token}"}
    upload = {"files": {"file": ("export.csv", JANUARY, "text/csv")}}

    run_id = client.post("/ingest/account-transactions", headers=headers, **upload).json()["run"][
        "run_id"
    ]
    assert client.post(f"/runs/{run_id}/take-back", json={}).status_code == 403  # No CSRF token.
    taken = client.post(f"/runs/{run_id}/take-back", json={}, headers=headers)
    assert taken.status_code == 200, taken.text
    changes = client.get(f"/runs/{run_id}").json()["run"]["changes"]
    assert [(change["action"], change["actor"]) for change in changes] == [
        ("imported", "ada"),
        ("taken_back", "ada"),
    ]

    # A program sends the same file again: it stays out.
    client.cookies.clear()
    again = client.post("/ingest/account-transactions", headers=bearer, **upload)
    assert again.status_code >= 400, again.text
    assert "taken_back_file" in again.text

    client.post("/auth/login", json={"username": "rea", "password": "rea-password"})
    headers = _csrf_headers(client)
    for action in ("take-back", "bring-back"):
        response = client.post(f"/runs/{run_id}/{action}", json={}, headers=headers)
        assert response.status_code == 403
    assert client.get("/runs/changes").status_code == 200


def test_the_terminal_and_the_wallboard_say_it_was_taken_back(tmp_path: Path) -> None:
    home = Household(tmp_path)
    kept = home.imported(JANUARY)
    out = home.imported(FEBRUARY)
    home.take_back(out)

    def terminal(command: str) -> dict:
        response = home.client.post("/control/terminal/execute", json={"command_line": command})
        assert response.status_code == 200, response.text
        return response.json()["execution"]

    marked = {line.split()[0]: line.endswith("taken back") for line in terminal("runs")["stdout_lines"]}
    assert marked == {kept: False, out: True}
    freshness = str(terminal("freshness"))
    assert kept in freshness and out not in freshness
    events = home.client.get("/api/wallboard/events").json()["events"]
    details = {event["event_id"]: event["detail"] for event in events}
    assert "taken back" in details[f"run:{out}"]
    assert "taken back" not in details[f"run:{kept}"]


def test_13_the_upgrade_only_adds_tables() -> None:
    """So the previous release still reads everything it knew."""
    migrations = Path(__file__).resolve().parents[1] / "migrations"
    for name in ("duckdb/0022_import_changes.sql", "postgres_run_metadata/0002_change_record.sql"):
        text = (migrations / name).read_text().upper()
        assert "CREATE TABLE" in text
        for word in ("ALTER TABLE", "DROP TABLE", "DELETE FROM", "UPDATE INGESTION"):
            assert word not in text, (name, word)


@pytest.mark.slow
@pytest.mark.integration
def test_published_tables_in_postgres_follow(tmp_path: Path) -> None:
    def household(name: str, dsn: str) -> tuple[Household, PostgresReportingStore]:
        home = Household(tmp_path / name)
        store = PostgresReportingStore(dsn, schema=name)
        home.install.published = store  # type: ignore[assignment]
        home.restart()
        return home, store

    def contents(store: PostgresReportingStore) -> dict[str, Counter]:
        names = store.fetchall_dicts(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = %s",
            [store.schema],
        )
        return {
            row["table_name"]: Counter(
                tuple(sorted((k, repr(v)) for k, v in line.items() if k not in _VARIES))
                for line in store.fetchall_dicts(f"SELECT * FROM {row['table_name']}")
            )
            for row in names
            if row["table_name"] not in _HISTORY and "_id" not in row["table_name"]
        }

    with running_postgres_container() as dsn:
        home, store = household("changed", dsn)
        home.imported(JANUARY)
        out = home.imported(FEBRUARY)
        before = contents(store)
        assert home.take_back(out).status_code == 200
        without = contents(store)
        assert without != before
        other, other_store = household("never", dsn)
        other.imported(JANUARY)
        never = contents(other_store)
        for table in set(without) | set(never):
            assert without.get(table, Counter()) == never.get(table, Counter()), table
        assert home.bring_back(out).status_code == 200
        assert contents(store) == before
