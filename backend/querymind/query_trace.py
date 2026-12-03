import re

from pglast import ast, enums, parse_sql
from pglast.stream import RawStream
from pglast.visitors import Visitor

CALENDAR_TYPES = {"date", "timestamp", "timestamptz"}
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])")


def query_trace(sql: str, attempt: int, metric: dict | None) -> dict:
    trace = QueryTraceVisitor()
    trace(parse_sql(sql))
    return {"sql": sql, "attempt": attempt, "metric": metric, "tables": sorted(trace.tables), "clauses": trace.clauses}


class QueryTraceVisitor(Visitor):
    def __init__(self):
        self.tables: set[str] = set()
        self.clauses: list[dict] = []
        self.scopes: dict[int, str] = {}

    def visit_RangeVar(self, ancestors, node):
        if node.schemaname == "marketplace":
            self.tables.add(node.relname)

    def visit_SelectStmt(self, ancestors, node):
        parent = abs(ancestors).node
        if isinstance(parent, ast.RawStmt):
            scope = "Main query"
        elif isinstance(parent, ast.CommonTableExpr):
            scope = parent.ctename
        elif isinstance(parent, ast.RangeSubselect) and parent.alias:
            scope = parent.alias.aliasname
        else:
            scope = f"Subquery {len(self.scopes)}"
        self.scopes[id(node)] = scope
        for expression in conjuncts(node.whereClause):
            self.add_filter(scope, "Where", expression)
        if node.groupClause:
            columns = ", ".join(RawStream()(group_expression(group, node.targetList)) for group in node.groupClause)
            self.clauses.append({"scope": scope, "kind": "Group by", "sql": columns, "date": False})
        for expression in conjuncts(node.havingClause):
            self.add_filter(scope, "Having", expression)

    def visit_JoinExpr(self, ancestors, node):
        scope = self.parent_scope(ancestors)
        for expression in conjuncts(node.quals):
            if (isinstance(expression, ast.A_Expr) and expression.name and expression.name[0].sval == "="
                and isinstance(expression.lexpr, ast.ColumnRef) and isinstance(expression.rexpr, ast.ColumnRef)):
                continue
            self.add_filter(scope, "Join condition", expression)

    def visit_FuncCall(self, ancestors, node):
        if node.agg_filter is not None:
            self.add_filter(self.parent_scope(ancestors), "Aggregate filter", node.agg_filter)

    def parent_scope(self, ancestors) -> str:
        select = ancestors.find_nearest(ast.SelectStmt)
        return self.scopes[id(select.node)]

    def add_filter(self, scope: str, kind: str, expression):
        dates = DateEvidence()
        dates(expression)
        self.clauses.append({"scope": scope, "kind": kind, "sql": RawStream()(expression),
                             "date": dates.typed_boundary or (dates.date_column and dates.date_literal)})


def conjuncts(expression):
    if isinstance(expression, ast.BoolExpr) and expression.boolop == enums.BoolExprType.AND_EXPR:
        for part in expression.args:
            yield from conjuncts(part)
    elif expression is not None:
        yield expression


def group_expression(expression, targets):
    if isinstance(expression, ast.A_Const) and isinstance(expression.val, ast.Integer):
        position = expression.val.ival
        if targets and 1 <= position <= len(targets):
            return targets[position - 1].val
    return expression


class DateEvidence(Visitor):
    def __init__(self):
        self.date_column = False
        self.date_literal = False
        self.typed_boundary = False

    def visit_ColumnRef(self, ancestors, node):
        if isinstance(node.fields[-1], ast.String) and node.fields[-1].sval.endswith("_at"):
            self.date_column = True

    def visit_A_Const(self, ancestors, node):
        if isinstance(node.val, ast.String) and ISO_DATE.match(node.val.sval):
            self.date_literal = True

    def visit_TypeCast(self, ancestors, node):
        if isinstance(node.arg, ast.A_Const) and node.typeName.names[-1].sval in CALENDAR_TYPES:
            self.typed_boundary = True

    def visit_SQLValueFunction(self, ancestors, node):
        self.typed_boundary = True

    def visit_FuncCall(self, ancestors, node):
        if node.funcname[-1].sval == "now":
            self.typed_boundary = True
