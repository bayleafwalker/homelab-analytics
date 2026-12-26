from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from psycopg import IsolationLevel, sql
from psycopg.rows import dict_row

from packages.storage.postgres_support import (
    configure_search_path,
    connect_with_retry,
    initialize_schema,
    validate_identifier,
)


def _postgres_dtype(dtype: str) -> str:
    translated = dtype
    translated = translated.replace("VARCHAR", "TEXT")
    translated = translated.replace("DECIMAL", "NUMERIC")
    return translated


class PostgresReportingStore:
    def __init__(self, dsn: str, *, schema: str = "public") -> None:
        self.dsn = dsn
        self.schema = schema
        initialize_schema(dsn, schema)

    def _connect(self, *, row_factory=None):
        connection = connect_with_retry(self.dsn, row_factory=row_factory)
        configure_search_path(connection, self.schema)
        return connection

    def table_exists(self, table_name: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT to_regclass(%s)",
                (table_name,),
            ).fetchone()
        return row is not None and row[0] is not None

    def column_names(self, table_name: str) -> list[str]:
        """Column names of ``table_name`` in ordinal order; empty when absent."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = %s AND table_name = %s "
                "ORDER BY ordinal_position",
                (self.schema, table_name),
            ).fetchall()
        return [str(row[0]) for row in rows]

    def ensure_table(self, table_name: str, columns: list[tuple[str, str]]) -> None:
        table_name = validate_identifier(table_name, kind="table")
        for name, _ in columns:
            validate_identifier(name, kind="column")
        ddl_columns = sql.SQL(", ").join(
            sql.SQL("{} {}").format(sql.Identifier(name), sql.SQL(_postgres_dtype(dtype)))
            for name, dtype in columns
        )
        with self._connect() as connection:
            connection.execute(
                sql.SQL("CREATE TABLE IF NOT EXISTS {}.{} ({})").format(
                    sql.Identifier(self.schema), sql.Identifier(table_name), ddl_columns
                )
            )
            if table_name in {"mart_subscription_summary", "mart_upcoming_fixed_costs_30d"} and any(
                name == "charge_id" for name, _ in columns
            ):
                connection.execute(
                    sql.SQL("ALTER TABLE {}.{} ADD COLUMN IF NOT EXISTS {} TEXT").format(
                        sql.Identifier(self.schema), sql.Identifier(table_name),
                        sql.Identifier("charge_id"),
                    )
                )
                row = connection.execute(
                    "SELECT data_type FROM information_schema.columns "
                    "WHERE table_schema = %s AND table_name = %s AND column_name = %s",
                    (self.schema, table_name, "charge_id"),
                ).fetchone()
                if row is None or row[0] != "text":
                    raise ValueError(f"Incompatible charge_id column in {self.schema}.{table_name}")

    def replace_rows(
        self,
        table_name: str,
        columns: list[tuple[str, str]],
        rows: list[dict[str, Any]],
    ) -> None:
        self.ensure_table(table_name, columns)
        column_names = [name for name, _ in columns]
        placeholders = ", ".join("%s" for _ in column_names)
        insert_sql = (
            f"INSERT INTO {table_name} ({', '.join(column_names)}) "
            f"VALUES ({placeholders})"
        )
        values = [
            [row.get(column_name) for column_name in column_names]
            for row in rows
        ]
        with self._connect() as connection:
            connection.execute(f"TRUNCATE TABLE {table_name}")
            if values:
                with connection.cursor() as cursor:
                    cursor.executemany(insert_sql, values)

    def replace_together(
        self,
        name: str,
        tables: Callable[
            [], Iterable[tuple[str, list[tuple[str, str]], list[dict[str, Any]]]]
        ],
    ) -> None:
        """Replace several tables in one transaction, one writer at a time.

        ``tables`` is read under the lock, so an older read cannot be written
        last. Rows are deleted, not truncated: a truncated table looks empty to
        a reader whose snapshot is older.
        """
        with self._connect() as connection:
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", (f"{self.schema}.{name}",)
            )
            for table_name, columns, rows in tables():
                table_name = validate_identifier(table_name, kind="table")
                names = [validate_identifier(c, kind="column") for c, _ in columns]
                ddl = ", ".join(f"{c} {_postgres_dtype(dtype)}" for c, dtype in columns)
                connection.execute(f"CREATE TABLE IF NOT EXISTS {table_name} ({ddl})")
                connection.execute(f"DELETE FROM {table_name}")
                if rows:
                    with connection.cursor() as cursor:
                        cursor.executemany(
                            f"INSERT INTO {table_name} ({', '.join(names)}) "
                            f"VALUES ({', '.join('%s' for _ in names)})",
                            [[row.get(c) for c in names] for row in rows],
                        )

    def fetch_together(
        self, queries: list[tuple[str, list[Any]]]
    ) -> list[list[dict[str, Any]]]:
        """Run the queries against one snapshot."""
        with self._connect(row_factory=dict_row) as connection:
            connection.commit()
            connection.isolation_level = IsolationLevel.REPEATABLE_READ
            return [list(connection.execute(q, params).fetchall()) for q, params in queries]

    def fetchall_dicts(
        self,
        sql: str,
        params: list[Any] | tuple[Any, ...] | None = None,
    ) -> list[dict[str, Any]]:
        with self._connect(row_factory=dict_row) as connection:
            return list(connection.execute(sql, params or ()).fetchall())

    def execute_statements(
        self,
        statements: list[tuple[str, list[Any]]],
    ) -> None:
        """Run ``(sql, params)`` statements in one transaction."""
        with self._connect() as connection:
            for sql, params in statements:
                connection.execute(sql, params)
