from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from math import isfinite

import psycopg

from .catalog import TABLES, CatalogSnapshot
from .performance import measure_phase

Scalar = str | int | float | bool | None


@dataclass(frozen=True)
class QueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple[Scalar, ...], ...]
    truncated: bool = False


class QueryExecutionError(RuntimeError):
    def __init__(self, message: str, *, repair_hint: str | None = None):
        super().__init__(message)
        self.repair_hint = repair_hint


@contextmanager
def reader_connection(dsn: str, *, consistent_snapshot: bool = False) -> Iterator[psycopg.Connection]:
    with psycopg.connect(dsn, connect_timeout=5) as connection:
        connection.read_only = True
        if consistent_snapshot:
            connection.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        connection.execute("SET LOCAL statement_timeout = '5s'")
        connection.execute("SET LOCAL search_path = pg_catalog")
        if connection.execute("SELECT current_user").fetchone() != ("querymind_reader",):
            raise QueryExecutionError("Connect with the querymind_reader role.")
        yield connection


class PostgresExecutor:
    def __init__(self, dsn: str, row_limit: int = 100):
        if row_limit < 1:
            raise ValueError("The row limit must be positive.")
        self.dsn = dsn
        self.row_limit = row_limit

    def load_catalog(self) -> CatalogSnapshot:
        try:
            with reader_connection(self.dsn, consistent_snapshot=True) as connection:
                rows = connection.execute("""
                    SELECT c.relname FROM pg_class AS c
                    JOIN pg_namespace AS n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'marketplace' AND c.relkind IN ('r', 'p')
                      AND c.relname = ANY(%s) AND has_table_privilege(c.oid, 'SELECT')
                    """, (list(TABLES),)).fetchall()
                tables = frozenset(name for (name,) in rows)
                categories = connection.execute(
                    "SELECT DISTINCT category FROM marketplace.products ORDER BY category"
                ).fetchall() if "products" in tables else []
                cities = connection.execute(
                    "SELECT DISTINCT city FROM marketplace.addresses ORDER BY city"
                ).fetchall() if "addresses" in tables else []
        except psycopg.Error as error:
            raise QueryExecutionError("The marketplace catalog could not be loaded.") from error
        return CatalogSnapshot(tables, tuple(name for (name,) in categories), tuple(name for (name,) in cities))

    def execute(self, validated_sql: str) -> QueryResult:
        with measure_phase("analytics_database"):
            return self._execute(validated_sql)

    def _execute(self, validated_sql: str) -> QueryResult:
        try:
            with reader_connection(self.dsn) as connection:
                connection.execute("SET LOCAL standard_conforming_strings = on")
                connection.execute("SET LOCAL TIME ZONE 'Asia/Kolkata'")
                with connection.cursor(name="querymind_result") as cursor:
                    cursor.execute(validated_sql)
                    rows = cursor.fetchmany(self.row_limit + 1)
                    columns = tuple(column.name for column in cursor.description)
        except (psycopg.errors.UndefinedColumn, psycopg.errors.UndefinedTable,
                psycopg.errors.AmbiguousColumn, psycopg.errors.GroupingError,
                psycopg.errors.UndefinedFunction, psycopg.errors.DatatypeMismatch) as error:
            raise QueryExecutionError(
                "PostgreSQL could not resolve part of the query.",
                repair_hint=error.diag.message_primary,
            ) from error
        except psycopg.errors.QueryCanceled as error:
            raise QueryExecutionError("The query exceeded the execution time limit.") from error
        except psycopg.Error as error:
            raise QueryExecutionError("The analytics database could not run the query.") from error

        values = tuple(tuple(serialize_scalar(value) for value in row) for row in rows[:self.row_limit])
        return QueryResult(columns, values, truncated=len(rows) > self.row_limit)


def serialize_scalar(value: object) -> Scalar:
    if isinstance(value, (date, datetime, time)):
        return value.isoformat()
    if isinstance(value, (Decimal, timedelta, list, tuple)):
        return str(value)
    if isinstance(value, float) and not isfinite(value):
        return str(value)
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return str(value)
