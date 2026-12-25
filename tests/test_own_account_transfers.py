"""Moves between two imported accounts are neither income nor spending.

Only the bank's own reference decides. All files here are synthetic.
"""

from __future__ import annotations

import dataclasses
import json
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.app import create_app
from packages.domains.finance.pipelines import bank_references
from packages.domains.finance.pipelines.account_transaction_service import (
    AccountTransactionService,
)
from packages.pipelines import warehouse_upgrade
from packages.pipelines.reporting_service import ReportingAccessMode, ReportingService
from packages.pipelines.transformation_service import TransformationService
from packages.pipelines.warehouse_upgrade import run_warehouse_upgrade
from packages.shared.settings import AppSettings
from packages.storage.duckdb_store import DuckDBStore
from packages.storage.ingestion_config import IngestionConfigRepository
from packages.storage.run_metadata import RunMetadataRepository
from tests.test_attention_record_api import DuckPublicationStore

HEADER = (
    '"Kirjauspäivä";"Arvopäivä";"Määrä EUROA";"Laji";"Selitys";"Saaja/Maksaja";'
    '"Saajan tilinumero";"Saajan pankin BIC";"Viite";"Viesti";"Arkistointitunnus"'
)
CARD_HEADER = (
    '"Kirjauspäivä";"Arvopäivä";"Määrä";"Kurssi";"Selite";"Maksaja";"Saaja";"Arkistointitunnus"'
)
REFERENCES = "transaction_bank_reference"


def _export(*rows: tuple[str, str, str, str]) -> bytes:
    """An OP account export of (day, amount, payee or payer, archive reference)."""
    lines = [f"{d};{d};{a};710;TILISIIRTO;{p};;;;;{r}" for d, a, p, r in rows]
    return "\n".join([HEADER, *lines, ""]).encode()


def _card(*rows: tuple[str, str, str, str]) -> bytes:
    lines = [f"{d};{d};{a};EUR;OSTO;{p};{p};{r}" for d, a, p, r in rows]
    return "\n".join([CARD_HEADER, *lines, ""]).encode()


CURRENT = _export(
    ("2026-10-02", "3000,00", "Example Employer", "C1"),
    ("2026-10-05", "-500,00", "Example Holder", "T1"),
    ("2026-10-06", "-80,00", "Example Grocer", "C2"),
    ("2026-10-31", "-250,00", "Example Holder", "T2"),
    ("2026-11-10", "-60,00", "Example Grocer", "C3"),
)
JOINT = _export(
    ("2026-10-05", "500,00", "Example Holder", "T1"),
    ("2026-10-07", "-400,00", "Example Landlord", "J1"),
    ("2026-11-01", "250,00", "Example Holder", "T2"),
)


class Household:
    """One install on disk; nothing but the uploads puts data into it."""

    def __init__(self, root: Path, *, published: DuckPublicationStore | None = None) -> None:
        root.mkdir(parents=True, exist_ok=True)
        self.root = root
        self.settings = dataclasses.replace(
            AppSettings.from_env({"HOMELAB_ANALYTICS_DATA_DIR": str(root)}),
            config_database_path=root / "runs.db",
        )
        self.path = Path(self.settings.resolved_analytics_database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.published = published
        self.start()

    def start(self) -> None:
        self.store = DuckDBStore.open(str(self.path))
        self.runs = RunMetadataRepository(self.root / "runs.db")
        self.service = AccountTransactionService(self.settings.landing_root, self.runs)
        self.transformation = TransformationService(self.store)
        control_plane = IngestionConfigRepository(self.root / "control.db")
        self.client = TestClient(
            create_app(
                self.service,
                config_repository=control_plane,
                transformation_service=self.transformation,
                reporting_service=ReportingService(
                    self.transformation,
                    publication_store=self.published,  # type: ignore[arg-type]
                    access_mode=(
                        ReportingAccessMode.PUBLISHED
                        if self.published
                        else ReportingAccessMode.WAREHOUSE
                    ),
                    control_plane_store=control_plane,
                ),
                enable_unsafe_admin=True,
            )
        )

    def upload(self, source: bytes, account: str, expect: int = 201) -> dict:
        response = self.client.post(
            "/ingest/account-transactions",
            data={"account_id": account},
            files={"file": ("export.csv", source, "text/csv")},
        )
        assert response.status_code == expect, response.text
        return response.json()

    def rows(self, report: str, **params: str) -> list[dict]:
        response = self.client.get(f"/reports/{report}", params=params)
        assert response.status_code == 200, response.text
        return response.json()["rows"]

    def map(self, month: str, **params: str) -> dict:
        return self.client.get("/reports/cashflow-map", params={"month": month, **params}).json()

    def totals(self) -> dict[str, tuple[float, float]]:
        """Income and spending by month, after checking that every page agrees."""
        monthly = {
            row["booking_month"]: (float(row["income"]), float(row["expense"]))
            for row in self.rows("monthly-cashflow")
        }
        payees = self.rows("monthly-cashflow-by-counterparty")
        categories = self.rows("spend-by-category-monthly")
        for month, (income, expense) in monthly.items():
            of_month = [row for row in payees if row["booking_month"] == month]
            assert sum(float(row["income"]) for row in of_month) == pytest.approx(income)
            assert sum(float(row["expense"]) for row in of_month) == pytest.approx(expense)
            assert sum(
                float(row["total_expense"]) for row in categories if row["booking_month"] == month
            ) == pytest.approx(expense)
            drawn = self.map(month)["totals"]
            assert (float(drawn["income"]), float(drawn["expense"])) == (income, expense)
            assert (float(drawn["mapped_income"]), float(drawn["mapped_expense"])) == (
                income,
                expense,
            )
            spent = self.store.fetchall(
                "SELECT COALESCE(SUM(total_expense), 0) FROM mart_spend_by_weekday_hour "
                "WHERE strftime(booked_at, '%Y-%m') = ?",
                [month],
            )[0][0]
            assert float(spent) == expense
        [dashboard] = self.rows("household-overview")
        assert monthly[dashboard["current_month"]] == (
            float(dashboard["cashflow_income"]),
            float(dashboard["cashflow_expense"]),
        )
        return monthly

    def refresh(self) -> None:
        self.transformation.refresh_publications(
            warehouse_upgrade.get_builtin_transformation_package_spec(
                "builtin_account_transactions"
            ).refresh_publication_keys
        )

    def facts(self) -> list[tuple]:
        return self.store.fetchall("SELECT * FROM fact_transaction ORDER BY transaction_id")

    def leave_as_previous_release(self) -> None:
        """The same facts, totals that count transfers, and none of the new tables."""
        self.store.execute(f"DELETE FROM {REFERENCES}")
        self.refresh()
        for view in ("fact_transaction_counted", "own_account_transfer_link"):
            self.store.execute(f"DROP VIEW {view}")
        for table in (REFERENCES, f"{REFERENCES}_run", "mart_own_account_transfers"):
            self.store.execute(f"DROP TABLE {table}")
        self.store.close()

    def upgrade(self, **kwargs: bool) -> dict:
        code, receipt = run_warehouse_upgrade(self.settings, **kwargs)
        assert code == 0, receipt
        return receipt


LINKED = {"2026-10": (3000.0, 480.0), "2026-11": (0.0, 60.0)}


@pytest.mark.parametrize("current_first", [True, False])
def test_both_orders_give_the_same_totals_and_every_page_agrees(
    tmp_path: Path, current_first: bool
) -> None:
    home = Household(tmp_path)
    files = [(CURRENT, "Current"), (JOINT, "Joint")]
    for source, account in files if current_first else reversed(files):
        home.upload(source, account)
    assert home.totals() == LINKED
    # Nothing is hidden: the balances still move.
    balances = {
        (row["account_id"], row["booking_month"]): float(row["net_change"])
        for row in home.rows("account-balance-trend")
    }
    assert balances[("Joint", "2026-10")] == 100.0


def test_the_map_says_what_is_left_out_on_both_sides_of_a_month_end(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    home.upload(JOINT, "Joint")
    october = home.map("2026-10")
    assert october["totals"]["transfers"] == "750.00"
    assert (october["totals"]["transfers_in"], october["totals"]["transfers_out"]) == (
        "500.00",
        "750.00",
    )
    assert "750.00 are not counted" in " ".join(d["message"] for d in october["disclosures"])
    november = home.map("2026-11")
    assert (november["totals"]["transfers_in"], november["totals"]["transfers_out"]) == (
        "250.00",
        "0.00",
    )
    [moved] = november["transfers"]
    assert (moved["expense_booked_at"], moved["income_booked_at"]) == ("2026-10-31", "2026-11-01")
    assert (moved["expense_account"], moved["income_account"]) == ("Current", "Joint")
    shown = home.map("2026-10", include_transfers="true")
    assert shown["totals"]["income"] == "3000.00"
    assert shown["totals"]["mapped_income"] == "3500.00"
    assert shown["totals"]["mapped_expense"] == "1230.00"


def test_a_side_that_is_not_imported_leaves_the_other_counted(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    assert home.totals() == {"2026-10": (3000.0, 830.0), "2026-11": (0.0, 60.0)}
    assert home.map("2026-10")["totals"]["transfers"] == "0.00"
    payees = {row["counterparty_name"] for row in home.rows("monthly-cashflow-by-counterparty")}
    assert "Example Holder" in payees


def test_importing_again_changes_nothing(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    run_id = home.upload(JOINT, "Joint")["run"]["run_id"]
    before = home.facts(), home.store.fetchall(f"SELECT * FROM {REFERENCES} ORDER BY ALL")
    home.upload(JOINT, "Joint", expect=409)
    # The same bookings in a longer file.
    longer = JOINT + _export(("2026-11-20", "-10,00", "Example Cafe", "J9")).split(b"\n", 1)[1]
    home.upload(longer, "Joint")
    assert home.totals() == {"2026-10": (3000.0, 480.0), "2026-11": (0.0, 70.0)}
    assert set(before[0]) < set(home.facts())
    assert set(before[1]) < set(home.store.fetchall(f"SELECT * FROM {REFERENCES}"))
    # Loading the references of a run again adds no row.
    count = bank_references.count_bank_references(home.store)
    run = home.service.get_run(run_id)
    bank_references.load_bank_references(
        home.store, bank_references.references_of(home.service, run), run_id=run_id
    )
    assert bank_references.count_bank_references(home.store) == count


def _linked(*accounts: tuple[str, bytes], root: Path) -> int:
    home = Household(root)
    for account, source in accounts:
        home.upload(source, account)
    return len(home.store.fetchall("SELECT * FROM own_account_transfer_link"))


OUT = _export(("2026-10-05", "-500,00", "Example Holder", "T1"))


@pytest.mark.parametrize(
    ("other", "account"),
    [
        (_export(("2026-10-05", "-499,00", "Example Holder", "T1")), "Joint"),
        (_export(("2026-10-05", "499,99", "Example Holder", "T1")), "Joint"),
        # Same amount and day, another reference: a coincidence.
        (_export(("2026-10-05", "500,00", "Example Holder", "T9")), "Joint"),
        # Another spelling of one name is not another account.
        (_export(("2026-10-05", "500,00", "Example Holder", "T1")), "current "),
    ],
)
def test_not_linked(tmp_path: Path, other: bytes, account: str) -> None:
    assert _linked(("Current", OUT), (account, other), root=tmp_path) == 0


def test_the_same_reference_with_equal_signs_and_amounts_is_not_linked(tmp_path: Path) -> None:
    # An upload like this is refused today; older rows may still look like it.
    home = Household(tmp_path)
    for account in ("Current", "Joint"):
        row = {
            "booked_at": "2026-10-05",
            "account_id": account,
            "counterparty_name": "Example Holder",
            "amount": "-500.00",
            "currency": "EUR",
            "provider_transaction_ref": "T1",
        }
        home.transformation.load_transactions([row], run_id=account)
        _reference(home, account, "T1", run_id=account)
    home.refresh()
    assert home.totals() == {"2026-10": (0.0, 1000.0)}


def _reference(
    home: Household, account: str, reference: str, *, run_id: str, kind: str | None = None
) -> None:
    key = bank_references.resolve_entity_key(
        {"account_id": account, "provider_transaction_ref": reference},
        bank_references.BANK_TRANSACTION_IDENTITY_STRATEGY,
    ).entity_key
    bank_references.load_bank_references(
        home.store,
        [
            {
                "row_number": 0,
                "reference_kind": kind or bank_references.OP_ARCHIVE_REFERENCE,
                "bank_reference": reference,
                "entity_key": key,
            }
        ],
        run_id=run_id,
    )


def test_a_reference_on_three_bookings_is_not_certain(tmp_path: Path) -> None:
    back = _export(("2026-10-05", "500,00", "Example Holder", "T1"))
    third = _export(("2026-10-05", "1,00", "Example Holder", "T1"))
    assert (
        _linked(("Current", OUT), ("Joint", back), ("Savings", third), root=tmp_path) == 0
    )


def test_references_of_other_files_are_not_a_banks(tmp_path: Path) -> None:
    """A file that numbers its rows 1, 2, 3 must not match another that does."""
    header = b"booked_at,account_id,counterparty_name,amount,currency,description,provider_transaction_ref\n"
    home = Household(tmp_path)
    home.upload(header + b"2026-10-05,A,Shop,-20.00,EUR,x,1\n", "A")
    home.upload(header + b"2026-10-09,B,Friend,20.00,EUR,x,1\n", "B")
    assert home.totals() == {"2026-10": (20.0, 20.0)}
    assert len(home.store.fetchall(f"SELECT * FROM {REFERENCES}_run")) == 2


def test_rows_of_an_import_that_go_and_come_back_take_the_links_with_them(
    tmp_path: Path,
) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    run_id = home.upload(JOINT, "Joint")["run"]["run_id"]
    home.store.execute(
        "CREATE TEMP TABLE aside AS SELECT * FROM fact_transaction_current WHERE run_id = ?",
        [run_id],
    )
    home.store.execute("DELETE FROM fact_transaction_current WHERE run_id = ?", [run_id])
    home.refresh()
    assert home.totals() == {"2026-10": (3000.0, 830.0), "2026-11": (0.0, 60.0)}
    home.store.execute("INSERT INTO fact_transaction_current SELECT * FROM aside")
    home.refresh()
    assert home.totals() == LINKED


def test_what_is_written_can_be_taken_back_and_is_read_again(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    home.upload(JOINT, "Joint")
    facts = home.facts()
    references = home.store.fetchall(f"SELECT * FROM {REFERENCES} ORDER BY ALL")
    # Taken back: empty the two tables and refresh. Every booking counts again.
    home.store.execute(f"DELETE FROM {REFERENCES}")
    home.store.execute(f"DELETE FROM {REFERENCES}_run")
    home.refresh()
    assert home.totals() == {"2026-10": (3500.0, 1230.0), "2026-11": (250.0, 60.0)}
    home.store.close()
    # The next start rebuilds them from the kept files, exactly.
    assert home.upgrade()["imports_read"] == 2
    home.start()
    assert home.totals() == LINKED
    assert home.store.fetchall(f"SELECT * FROM {REFERENCES} ORDER BY ALL") == references
    assert home.facts() == facts


def test_four_accounts_imported_by_the_previous_release_link_after_the_upgrade(
    tmp_path: Path,
) -> None:
    current = _export(
        ("2026-10-02", "3000,00", "Example Employer", "C1"),
        ("2026-10-05", "-500,00", "Example Holder", "T1"),
        ("2026-10-12", "-300,00", "Example Holder", "T2"),
        ("2026-10-15", "-120,00", "Example Card Company", "C2"),
        ("2026-10-31", "-200,00", "Example Holder", "T3"),
    )
    joint = _export(
        ("2026-10-05", "500,00", "Example Holder", "T1"),
        ("2026-10-20", "-50,00", "Example Holder", "T4"),
        ("2026-10-21", "-400,00", "Example Landlord", "J1"),
    )
    savings = _export(
        ("2026-10-12", "300,00", "Example Holder", "T2"),
        ("2026-10-20", "50,00", "Example Holder", "T4"),
        ("2026-11-01", "200,00", "Example Holder", "T3"),
    )
    card = _card(
        ("2026-10-10", "-120", "Example Shop", "K1"),
        ("2026-10-17", "120", "Example Holder", "K2"),
    )
    home = Household(tmp_path)
    home.upload(current, "Current")
    home.upload(joint, "Joint")
    home.upload(savings, "Savings")
    home.upload(card, "Card")
    facts = home.facts()
    home.leave_as_previous_release()

    assert home.upgrade(check_only=True)["imports_to_read"] == 4
    receipt = home.upgrade()
    assert (receipt["status"], receipt["imports_read"]) == ("current", 4)
    home.start()
    assert home.facts() == facts
    # The card bill (120 out of Current, 120 into Card) stays on both sides.
    assert home.totals() == {"2026-10": (3120.0, 640.0), "2026-11": (0.0, 0.0)}
    assert home.map("2026-10")["totals"]["transfers"] == "1050.00"
    links = home.store.fetchall(
        "SELECT expense_account_id, income_account_id, amount "
        "FROM mart_own_account_transfers ORDER BY amount"
    )
    assert links == [
        ("Joint", "Savings", Decimal("50")),
        ("Current", "Savings", Decimal("200")),
        ("Current", "Savings", Decimal("300")),
        ("Current", "Joint", Decimal("500")),
    ]
    home.store.close()
    assert "imports_read" not in home.upgrade()


def test_the_next_import_also_reads_the_earlier_ones(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    home.leave_as_previous_release()
    home.start()
    home.upload(JOINT, "Joint")
    assert home.totals() == LINKED


def test_the_upgrade_publishes_and_repeats_after_a_failed_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    published = DuckPublicationStore()
    home = Household(tmp_path, published=published)
    home.upload(CURRENT, "Current")
    home.upload(JOINT, "Joint")
    # The previous release published totals that count transfers.
    home.store.execute(f"DELETE FROM {REFERENCES}")
    home.refresh()
    ReportingService(
        home.transformation,
        publication_store=published,  # type: ignore[arg-type]
        access_mode=ReportingAccessMode.PUBLISHED,
    ).publish_publications(
        [row[0] for row in published.store.fetchall("SHOW TABLES") if row[0].startswith("mart_")]
    )
    published.store.execute("DROP TABLE mart_own_account_transfers")
    assert home.totals()["2026-10"] == (3500.0, 1230.0)
    home.leave_as_previous_release()

    monkeypatch.setattr(warehouse_upgrade, "_postgres_target", lambda settings: ("dsn", "s"))
    monkeypatch.setattr(
        warehouse_upgrade, "legacy_published_relations", lambda connection, schema: []
    )
    monkeypatch.setattr(warehouse_upgrade, "connect_with_retry", lambda dsn: DuckDBStore.memory().connection)
    monkeypatch.setattr(
        warehouse_upgrade,
        "_published_tables",
        lambda target, names: [name for name in names if published.table_exists(name)],
    )

    def refuse(*args: object, **kwargs: object) -> None:
        raise RuntimeError("no connection")

    monkeypatch.setattr(warehouse_upgrade, "PostgresReportingStore", refuse)
    assert "no connection" in home.upgrade()["transfer_links_error"]
    monkeypatch.setattr(
        warehouse_upgrade, "PostgresReportingStore", lambda dsn, schema: published
    )
    assert "transfer_links_error" not in home.upgrade()
    home.start()
    assert home.totals() == LINKED
    assert home.map("2026-10")["totals"]["transfers"] == "750.00"


def test_an_unreadable_kept_file_is_reported_and_stays_counted(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    run = home.service.get_run(home.upload(JOINT, "Joint")["run"]["run_id"])
    home.leave_as_previous_release()
    manifest = Path(home.settings.landing_root) / run.manifest_path
    kept = manifest.read_bytes()
    manifest.unlink()
    receipt = home.upgrade()
    assert (receipt["imports_read"], receipt["imports_unreadable"]) == (1, [run.run_id])
    home.start()
    assert home.totals() == {"2026-10": (3500.0, 1230.0), "2026-11": (250.0, 60.0)}
    home.store.close()
    manifest.write_bytes(kept)
    assert home.upgrade()["imports_read"] == 1
    home.start()
    assert home.totals() == LINKED


@pytest.mark.parametrize("damage", ["emptied", "cut", "gone"])
def test_own_transfers_stay_left_out_when_the_original_was_damaged(
    tmp_path: Path, damage: str
) -> None:
    """The converted copy names the references; a damaged original proves nothing."""
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    run = home.service.get_run(home.upload(JOINT, "Joint")["run"]["run_id"])
    home.leave_as_previous_release()
    original = Path(home.settings.landing_root) / run.raw_path
    if damage == "gone":
        original.unlink()
    else:
        original.write_bytes(b"" if damage == "emptied" else JOINT[: len(JOINT) // 2])
    receipt = home.upgrade()
    assert (receipt["imports_read"], receipt.get("imports_unreadable")) == (2, None)
    home.start()
    assert home.totals() == LINKED


def test_a_cut_converted_copy_is_read_again_once_it_is_whole(tmp_path: Path) -> None:
    home = Household(tmp_path)
    home.upload(CURRENT, "Current")
    run = home.service.get_run(home.upload(JOINT, "Joint")["run"]["run_id"])
    home.leave_as_previous_release()
    landing = Path(home.settings.landing_root)
    copy = landing / json.loads((landing / run.manifest_path).read_bytes())["canonical_path"]
    whole = copy.read_bytes()
    copy.write_bytes(b"\n".join(whole.split(b"\n")[:2]) + b"\n")
    assert home.upgrade()["imports_unreadable"] == [run.run_id]
    home.start()
    home.store.close()
    copy.write_bytes(whole)
    assert home.upgrade()["imports_read"] == 1
    home.start()
    assert home.totals() == LINKED
