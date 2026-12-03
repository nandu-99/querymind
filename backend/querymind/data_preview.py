from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, HTTPException, Query
from psycopg import sql
from pydantic import BaseModel

from .catalog import TABLES
from .database import QueryExecutionError, Scalar, reader_connection, serialize_scalar
from .schema import read_marketplace_schema


class RowsPage(BaseModel):
    columns: list[str]
    rows: list[list[Scalar]]
    page: int
    page_size: int
    total_rows: int
    matching_rows: int
    has_more: bool


def data_preview_router(dsn: str) -> APIRouter:
    router = APIRouter()

    @router.get("/api/data/{table_name}/rows")
    def get_rows(
        table_name: str,
        page: Annotated[int, Query(ge=1, le=2_147_483_647)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
        sort: Annotated[str | None, Query(max_length=63)] = None,
        direction: Literal["asc", "desc"] = "asc",
        filter_column: Annotated[str | None, Query(max_length=63)] = None,
        filter_value: Annotated[str | None, Query(max_length=256)] = None,
    ) -> RowsPage:
        if table_name not in TABLES:
            raise HTTPException(status_code=404, detail="Marketplace table not found.")
        if (filter_column is None) != (filter_value is None):
            raise HTTPException(status_code=422, detail="Choose a column and enter a value to filter.")
        if filter_value is not None and (not filter_value.strip() or "\0" in filter_value):
            raise HTTPException(status_code=422, detail="Enter a valid filter value.")

        try:
            with reader_connection(dsn, consistent_snapshot=True) as connection:
                schema = read_marketplace_schema(connection, [table_name])
                if not schema.tables:
                    raise HTTPException(status_code=404, detail="Marketplace table not found.")
                table = schema.tables[0]
                types = {column.name: column.data_type for column in table.columns}
                if sort is not None and sort not in types:
                    raise HTTPException(status_code=422, detail="Choose a valid sort column.")
                if filter_column is not None and filter_column not in types:
                    raise HTTPException(status_code=422, detail="Choose a valid filter column.")

                relation = sql.Identifier(schema.name, table.name)
                where = sql.SQL("")
                filter_params: list[str] = []
                if filter_column is not None and filter_value is not None:
                    predicate = (" WHERE strpos(lower({}), lower(%s)) > 0"
                                 if types[filter_column] == "text" else " WHERE {} = %s")
                    where = sql.SQL(predicate).format(sql.Identifier(filter_column))
                    filter_params.append(filter_value)

                order = []
                if sort is not None:
                    order.append(sql.Identifier(sort) + sql.SQL(" DESC NULLS LAST" if direction == "desc" else " ASC NULLS LAST"))
                order.extend(sql.Identifier(name) for name in (table.primary_key or types) if name != sort)
                query = sql.SQL("SELECT {} FROM {}{} ORDER BY {} LIMIT %s OFFSET %s").format(
                    sql.SQL(", ").join(map(sql.Identifier, types)), relation, where, sql.SQL(", ").join(order),
                )
                offset = (page - 1) * page_size
                connection.execute("SET LOCAL TIME ZONE 'Asia/Kolkata'")
                rows = connection.execute(query, [*filter_params, page_size, offset]).fetchall()
                count = sql.SQL("SELECT count(*) FROM {}").format(relation)
                total_rows = connection.execute(count).fetchone()[0]
                matching_rows = total_rows
                if filter_params:
                    matching_rows = connection.execute(count + where, filter_params).fetchone()[0]
        except psycopg.DataError as error:
            raise HTTPException(status_code=422, detail="The filter value does not match the column type.") from error
        except (psycopg.Error, QueryExecutionError) as error:
            raise HTTPException(status_code=503, detail="The table preview is unavailable.") from error

        return RowsPage(
            columns=list(types), rows=[[serialize_scalar(value) for value in row] for row in rows],
            page=page, page_size=page_size, total_rows=total_rows, matching_rows=matching_rows,
            has_more=offset + page_size < matching_rows,
        )

    return router
