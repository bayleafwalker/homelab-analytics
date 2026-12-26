"""Compare an install with one that only ever had the imports that count.

All data here is synthetic.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from packages.pipelines.reporting_snapshots import SNAPSHOT_TABLE
from tests.test_saved_uploads import Install

HEADER = "booked_at,account_id,counterparty_name,amount,currency,description\n"

# Run ids and times differ between two installs, and the audit is a history.
_VARIES = {
    "run_id",
    "sk",
    "reconciled_at",
    "captured_at",
    "refreshed_at",
    "generated_at",
    "computed_at",
    "contract_version",
    "landed_at",
}
#: The stamp covers landing times and run ids, which differ between installs.
_HISTORY = {
    "transformation_audit",
    "reporting_publication_snapshot_closed",
    "almanac_published_stamp",
    "almanac_file",
}


def csv(*rows: tuple[str, str, str, str] | tuple[str, str, str, str, str]) -> bytes:
    """Rows of (date, account, payee, amount[, description])."""
    lines = [
        f"{row[0]},{row[1]},{row[2]},{row[3]},EUR,{row[4] if len(row) > 4 else ''}\n"  # type: ignore[misc]
        for row in rows
    ]
    return (HEADER + "".join(lines)).encode()


_FILE_FACTS = (
    "fact_budget_target",
    "fact_contract_price",
    "fact_loan_repayment",
    "fact_subscription_charge",
)


class Household:
    def __init__(self, root: Path) -> None:
        root.mkdir(parents=True, exist_ok=True)
        self.root = root
        self.install = Install(root)
        self.client = self.install.client()

    def restart(self) -> None:
        self.client = self.install.client()
        with self.client:  # Runs what the API does when it starts.
            pass

    def upload(self, source: bytes, name: str = "export.csv", account: str | None = None):
        return self.client.post(
            "/ingest/account-transactions",
            data={"account_id": account} if account else {},
            files={"file": (name, source, "text/csv")},
        )

    def imported(self, source: bytes, name: str = "export.csv", account: str | None = None) -> str:
        response = self.upload(source, name, account)
        assert response.status_code == 201, response.text
        return str(response.json()["run"]["run_id"])

    def take_back(self, run_id: str, **body: Any):
        return self.client.post(f"/runs/{run_id}/take-back", json=body)

    def bring_back(self, run_id: str, **body: Any):
        return self.client.post(f"/runs/{run_id}/bring-back", json=body)

    def run(self, run_id: str) -> dict[str, Any]:
        return self.client.get(f"/runs/{run_id}").json()["run"]

    def published(self) -> dict[str, Counter]:
        return table_contents(self.install.published.store)

    def warehouse(self) -> dict[str, Counter]:
        """Current rows and marts; not the evidence, which keeps everything."""
        store = self.install.warehouse
        names = [
            name
            for (name,) in store.fetchall(
                "SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'mart_%'"
            )
        ]
        contents = {name: _rows(store, f"SELECT * FROM {name}") for name in names}
        contents["fact_transaction_current"] = _rows(
            store,
            "SELECT * EXCLUDE (current_observation_id) FROM fact_transaction_current",
        )
        contents["transaction_entity"] = _rows(
            store,
            "SELECT entity_key, status, observation_count FROM transaction_entity",
        )
        for view in ("dim_account", "dim_counterparty"):
            contents[view] = _rows(
                store,
                f"SELECT * EXCLUDE (sk, valid_from, valid_to, source_system, source_run_id) "
                f"FROM {view} WHERE is_current",
            )
        for fact in _FILE_FACTS:
            contents[fact] = _rows(store, f"SELECT * FROM {fact}")
        for view in ("dim_budget", "dim_contract", "dim_loan"):
            contents[view] = _rows(
                store,
                f"SELECT * EXCLUDE (sk, valid_from, valid_to, is_current, source_system, "
                f"source_run_id) FROM {view} WHERE is_current",
            )
        return contents


def table_contents(store: Any) -> dict[str, Counter]:
    names = [
        name
        for (name,) in store.fetchall(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
        )
        if name not in _HISTORY
    ]
    contents = {name: _rows(store, f"SELECT * FROM {name}") for name in names}
    if SNAPSHOT_TABLE in contents:
        # Snapshots of earlier months stay: they are what was shown at the time.
        newest = f"(SELECT max(reference_month) FROM {SNAPSHOT_TABLE})"
        contents[SNAPSHOT_TABLE] = _rows(
            store, f"SELECT * FROM {SNAPSHOT_TABLE} WHERE reference_month = {newest}"
        )
    return contents


def _rows(store: Any, sql: str) -> Counter:
    return Counter(
        tuple(
            sorted(
                (key, _unordered(value) if key == "rows_json" else repr(value))
                for key, value in row.items()
                if key not in _VARIES and not key.endswith("_id") or key in _KEPT_IDS
            )
        )
        for row in store.fetchall_dicts(sql)
    )


def _unordered(rows_json: str) -> str:
    """A snapshot's rows; those that tie in the mart come in any order."""
    return repr(sorted(json.dumps(row, sort_keys=True) for row in json.loads(rows_json)))


#: Ids that a person gave, not ones the app makes up.
_KEPT_IDS = {"account_id", "category_id", "counterparty_id", "budget_id", "contract_id", "loan_id"}


def assert_same_figures(left: Household, right: Household) -> None:
    for kind in ("published", "warehouse"):
        a, b = getattr(left, kind)(), getattr(right, kind)()
        for name in sorted(a.keys() | b.keys()):
            one, two = a.get(name, Counter()), b.get(name, Counter())
            assert one == two, (kind, name, list((one - two))[:3], list((two - one))[:3])
