import psycopg
from fastapi import APIRouter, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from .catalog import ENTRIES, TABLES
from .database import QueryExecutionError, reader_connection


class Column(BaseModel):
    name: str
    data_type: str
    nullable: bool


class Table(BaseModel):
    name: str
    columns: list[Column] = Field(default_factory=list)
    primary_key: list[str] = Field(default_factory=list)
    unique_keys: list[list[str]] = Field(default_factory=list)
    definitions: list[str] = Field(default_factory=list)


class ColumnPair(BaseModel):
    source: str
    target: str


class Relationship(BaseModel):
    name: str
    source_table: str
    target_table: str
    columns: list[ColumnPair]


class MarketplaceSchema(BaseModel):
    name: str
    tables: list[Table]
    relationships: list[Relationship]


def schema_router(dsn: str) -> APIRouter:
    router = APIRouter()

    @router.get("/api/schema")
    def get_schema() -> MarketplaceSchema:
        try:
            return read_schema(dsn)
        except (psycopg.Error, QueryExecutionError) as error:
            raise HTTPException(status_code=503, detail="The marketplace schema is unavailable.") from error

    return router


def read_schema(dsn: str) -> MarketplaceSchema:
    with reader_connection(dsn, consistent_snapshot=True) as connection:
        return read_marketplace_schema(connection, list(TABLES))


def read_marketplace_schema(connection: psycopg.Connection, allowed_tables: list[str]) -> MarketplaceSchema:
    tables: dict[str, Table] = {}
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute("""
            SELECT c.relname AS table_name, a.attname AS name,
                   format_type(a.atttypid, a.atttypmod) AS data_type, NOT a.attnotnull AS nullable
            FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            JOIN pg_attribute AS a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
            WHERE n.nspname = 'marketplace' AND c.relkind IN ('r', 'p') AND c.relname = ANY(%s)
              AND has_table_privilege(c.oid, 'SELECT')
            ORDER BY c.relname, a.attnum
            """, (allowed_tables,))
        for row in cursor:
            name = row["table_name"]
            if name not in tables:
                tables[name] = Table(name=name)
            tables[name].columns.append(Column(name=row["name"], data_type=row["data_type"], nullable=row["nullable"]))

        for table in tables.values():
            table.definitions = [entry.rule for entry in ENTRIES
                                 if table.name in entry.tables and all(name in tables for name in entry.tables)]

        cursor.execute("""
            SELECT k.conname AS name, k.contype AS kind, source.relname AS source_table,
                   CASE WHEN target_ns.nspname = 'marketplace' THEN target.relname END AS target_table,
                   array_agg(local_column.attname ORDER BY key.ordinality) AS source_columns,
                   array_agg(remote_column.attname ORDER BY key.ordinality) AS target_columns
            FROM pg_constraint AS k
            JOIN pg_class AS source ON source.oid = k.conrelid
            JOIN pg_namespace AS source_ns ON source_ns.oid = source.relnamespace
            CROSS JOIN LATERAL unnest(k.conkey) WITH ORDINALITY AS key(attnum, ordinality)
            JOIN pg_attribute AS local_column ON local_column.attrelid = source.oid AND local_column.attnum = key.attnum
            LEFT JOIN pg_class AS target ON target.oid = k.confrelid
            LEFT JOIN pg_namespace AS target_ns ON target_ns.oid = target.relnamespace
            LEFT JOIN pg_attribute AS remote_column
                ON remote_column.attrelid = target.oid AND remote_column.attnum = k.confkey[key.ordinality]
            WHERE source_ns.nspname = 'marketplace' AND source.relname = ANY(%s) AND k.contype IN ('p', 'u', 'f')
            GROUP BY k.oid, source.relname, target.relname, target_ns.nspname
            ORDER BY source.relname, k.conname
            """, (list(tables),))
        relationships = []
        for constraint in cursor:
            source = constraint["source_table"]
            names = constraint["source_columns"]
            if constraint["kind"] == "p":
                tables[source].primary_key = names
            elif constraint["kind"] == "u":
                tables[source].unique_keys.append(names)
            elif constraint["target_table"] in tables:
                relationships.append(Relationship(
                    name=constraint["name"],
                    source_table=source,
                    target_table=constraint["target_table"],
                    columns=[ColumnPair(source=left, target=right)
                             for left, right in zip(names, constraint["target_columns"], strict=True)],
                ))
    return MarketplaceSchema(name="marketplace", tables=list(tables.values()), relationships=relationships)
