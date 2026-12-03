from pglast import ast, enums, parse_sql
from pglast.parser import ParseError
from pglast.stream import RawStream

from .catalog import TABLES

FUNCTIONS = {
    "abs", "avg", "btrim", "ceil", "count", "date_part", "date_trunc", "dense_rank", "extract",
    "floor", "lag", "lead", "lower", "max", "min", "now", "rank", "round", "row_number", "sum", "upper",
}
TYPES = {"bool", "date", "float4", "float8", "int2", "int4", "int8", "interval", "numeric", "text",
         "timestamp", "timestamptz", "varchar"}
OPERATORS = {"+", "-", "*", "/", "%", "=", "<>", "!=", ">", "<", ">=", "<=",
             "~~", "!~~", "~~*", "!~~*", "BETWEEN", "NOT BETWEEN"}
NODES = {
    "A_ArrayExpr", "A_Const", "A_Expr", "A_Star", "Alias", "Boolean", "BoolExpr", "BooleanTest",
    "CaseExpr", "CaseWhen", "CoalesceExpr", "ColumnRef", "Float", "FuncCall", "Integer", "JoinExpr",
    "MinMaxExpr", "NullTest", "RangeSubselect", "RangeVar", "ResTarget", "SelectStmt", "SortBy",
    "SQLValueFunction", "String", "SubLink", "TypeCast", "TypeName", "WindowDef",
}
DATE_VALUES = {
    enums.SQLValueFunctionOp.SVFOP_CURRENT_DATE,
    enums.SQLValueFunctionOp.SVFOP_CURRENT_TIMESTAMP,
    enums.SQLValueFunctionOp.SVFOP_CURRENT_TIMESTAMP_N,
}


class RejectedSQL(ValueError):
    pass


class RepairableSQL(RejectedSQL):
    pass


class InvalidSQL(RepairableSQL):
    pass


def validate_sql(sql: str) -> str:
    if not sql.strip() or len(sql) > 16_000 or "\0" in sql:
        raise RejectedSQL("SQL must contain one reasonably sized SELECT.")
    try:
        statements = parse_sql(sql)
    except ParseError as error:
        raise InvalidSQL("PostgreSQL could not parse the generated SQL.") from error
    if len(statements) != 1 or not isinstance(statements[0].stmt, ast.SelectStmt):
        raise RejectedSQL("Only one SELECT statement is allowed.")
    statement = statements[0].stmt
    try:
        _check(statement, frozenset())
        return RawStream()(statement)
    except RecursionError as error:
        raise RejectedSQL("The query nesting is too deep.") from error


def _check(value: object, ctes: frozenset[str]) -> None:
    if isinstance(value, tuple):
        for item in value:
            _check(item, ctes)
        return
    if not isinstance(value, ast.Node):
        return
    if type(value).__name__ not in NODES:
        raise RejectedSQL("The query uses a SQL construct outside the supported analytical subset.")

    if isinstance(value, ast.SelectStmt):
        if value.intoClause or value.lockingClause:
            raise RejectedSQL("SELECT INTO and row locks are unavailable.")
        if value.withClause:
            ctes = _check_ctes(value.withClause, ctes)
    elif isinstance(value, ast.RangeVar):
        allowed_table = value.schemaname == "marketplace" and value.relname in TABLES
        allowed_cte = value.schemaname is None and value.relname in ctes
        if value.catalogname or not (allowed_table or allowed_cte):
            raise RejectedSQL("Use an approved marketplace table or a CTE defined in this query.")
    elif isinstance(value, ast.FuncCall):
        names = tuple(part.sval for part in value.funcname)
        if names not in {(names[-1],), ("pg_catalog", names[-1])}:
            raise RejectedSQL("Only PostgreSQL's approved analytics functions are allowed.")
        if names[-1] == "timezone":
            raise RepairableSQL(
                "AT TIME ZONE and timezone() are unsupported. The session uses Asia/Kolkata. "
                "For local reporting dates, use an inclusive DATE start and exclusive DATE end directly against "
                "the timestamp, or DATE_TRUNC for grouping. Preserve any explicitly requested UTC offset "
                "in a TIMESTAMPTZ literal."
            )
        if names[-1] not in FUNCTIONS:
            raise RejectedSQL("The query uses a function outside the analytics allowlist.")
    elif isinstance(value, ast.TypeName):
        names = tuple(part.sval for part in value.names)
        if names not in {(names[-1],), ("pg_catalog", names[-1])} or names[-1] not in TYPES:
            raise RejectedSQL("The query uses a type outside the analytics allowlist.")
    elif isinstance(value, ast.A_Expr) and value.name:
        if len(value.name) != 1 or value.name[0].sval not in OPERATORS:
            raise RejectedSQL("The query uses an operator outside the analytics allowlist.")
    elif isinstance(value, ast.SortBy) and value.useOp:
        raise RejectedSQL("ORDER BY USING is unavailable.")
    elif isinstance(value, ast.SQLValueFunction) and value.op not in DATE_VALUES:
        raise RejectedSQL("Only current date and timestamp value expressions are supported.")

    for attribute in value:
        if attribute != "withClause":
            _check(getattr(value, attribute), ctes)


def _check_ctes(clause: ast.WithClause, ctes: frozenset[str]) -> frozenset[str]:
    if clause.recursive:
        raise RejectedSQL("Recursive queries are unavailable.")
    for cte in clause.ctes:
        if not isinstance(cte.ctequery, ast.SelectStmt):
            raise RejectedSQL("CTEs must be read-only SELECT queries.")
        _check(cte.ctequery, ctes)
        ctes = ctes | {cte.ctename}
    return ctes
