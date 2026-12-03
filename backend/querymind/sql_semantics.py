import re
from itertools import chain

from pglast import ast, enums, parse_sql
from pglast.visitors import Visitor

DELIVERY_JOIN_HINT = (
    "The address belongs to the order's delivery_address_id. Join orders.delivery_address_id to addresses.id. "
    "An order ID does not identify a customer."
)
SHIPMENT_GRAIN_HINT = (
    "The shipment-count condition is evaluated per city. First qualify each order using its own shipment count, "
    "then count the qualifying orders by delivery city."
)
PAYMENT_GRAIN_HINT = (
    "Summing captured payments after joining raw order lines can repeat each payment. Qualify orders with EXISTS "
    "or a one-row-per-order relation, then sum the payment rows without joining the raw order lines again."
)
CURRENCY_PRECISION_HINT = "Preserve paise in currency totals. Use the exact SUM or round to at least two decimal places."
ORDER_KEYS = {("orders", "id"), ("shipments", "order_id"), ("payments", "order_id"), ("order_items", "order_id")}


def semantic_issue(sql: str, question: str) -> str | None:
    """Inspect SQL that has already passed the read-only policy."""
    checks = SemanticChecks(question)
    checks(parse_sql(sql))
    return checks.issue


class SemanticChecks(Visitor):
    def __init__(self, question: str):
        self.question = question.casefold()
        self.issue = None

    def visit_SelectStmt(self, ancestors, node):
        if self.issue:
            return
        sources, predicates = select_sources(node)
        equalities = tuple(
            (column(expression.lexpr, sources), column(expression.rexpr, sources))
            for predicate in predicates
            for expression in conjuncts(predicate)
            if operator(expression) == "="
        )
        for lhs, rhs in equalities:
            pair = {lhs, rhs}
            if ("addresses", "customer_id") in pair and pair & ORDER_KEYS:
                self.issue = DELIVERY_JOIN_HINT
                return
        if city_level_shipment_count(node, sources, self.question):
            self.issue = SHIPMENT_GRAIN_HINT
            return
        for target in node.targetList or ():
            expression = target.val
            rounded = function_args(expression, "round")
            aggregate = rounded[0] if rounded else expression
            summands = function_args(aggregate, "sum")
            if not summands:
                continue
            if money_column(summands[0], sources) and rounded and loses_paise(rounded, self.question):
                self.issue = CURRENCY_PRECISION_HINT
                return
            if column(summands[0], sources) == ("payments", "amount_inr") and raw_payment_item_join(
                equalities, predicates, sources,
            ):
                self.issue = PAYMENT_GRAIN_HINT
                return


def select_sources(node):
    sources = {}
    predicates = [node.whereClause]

    def collect(source):
        if isinstance(source, ast.RangeVar) and source.schemaname == "marketplace":
            name = source.alias.aliasname if source.alias else source.relname
            sources[name] = source.relname
        elif isinstance(source, ast.JoinExpr) and source.alias is None:
            predicates.append(source.quals)
            collect(source.larg)
            collect(source.rarg)

    for source in node.fromClause or ():
        collect(source)
    return sources, predicates


def column(node, sources):
    if not isinstance(node, ast.ColumnRef) or not all(isinstance(part, ast.String) for part in node.fields):
        return None
    names = tuple(part.sval for part in node.fields)
    if len(names) == 2 and names[0] in sources:
        return sources[names[0]], names[1]
    if len(names) == 3 and names[0] == "marketplace" and names[1] in sources:
        return sources[names[1]], names[2]
    return None


def conjuncts(node):
    if isinstance(node, ast.BoolExpr) and node.boolop == enums.BoolExprType.AND_EXPR:
        return chain.from_iterable(conjuncts(child) for child in node.args)
    return (node,)


def operator(node):
    if isinstance(node, ast.A_Expr) and node.kind == enums.A_Expr_Kind.AEXPR_OP and len(node.name or ()) == 1:
        return node.name[0].sval
    return None


def function_args(node, name):
    if isinstance(node, ast.FuncCall) and node.funcname[-1].sval == name and node.over is None:
        return node.args or ()
    return ()


def integer(node):
    if isinstance(node, ast.A_Const) and isinstance(node.val, ast.Integer):
        return node.val.ival
    return None


def city_level_shipment_count(node, sources, question):
    if not re.search(r"\borders?\b.*\b(split|multiple)\b.*\bshipments?\b", question):
        return False
    if not node.groupClause or not node.havingClause:
        return False
    groups = []
    targets = node.targetList or ()
    for group in node.groupClause:
        index = integer(group)
        expression = targets[index - 1].val if index is not None and 0 < index <= len(targets) else group
        groups.append(column(expression, sources))
    if groups != [("addresses", "city")]:
        return False
    for predicate in conjuncts(node.havingClause):
        if operator(predicate) not in {">", ">="}:
            continue
        arguments = function_args(predicate.lexpr, "count")
        threshold = integer(predicate.rexpr)
        if arguments and column(arguments[0], sources) == ("shipments", "id") and threshold in {1, 2}:
            return True
    return False


def raw_payment_item_join(equalities, predicates, sources):
    if list(sources.values()).count("order_items") != 1 or list(sources.values()).count("payments") != 1:
        return False
    links = {frozenset(pair) for pair in equalities}
    item = ("order_items", "order_id")
    payment = ("payments", "order_id")
    order = ("orders", "id")
    linked = frozenset((item, payment)) in links or {frozenset((item, order)), frozenset((payment, order))} <= links
    if not linked:
        return False
    for predicate in predicates:
        for expression in conjuncts(predicate):
            if operator(expression) == "=" and ("order_items", "line_number") in (
                column(expression.lexpr, sources), column(expression.rexpr, sources),
            ):
                return False
    return True


def money_column(node, sources):
    if operator(node) == "*":
        return money_column(node.lexpr, sources) or money_column(node.rexpr, sources)
    identity = column(node, sources)
    return identity in {("payments", "amount_inr"), ("refunds", "amount_inr"), ("order_items", "unit_price_inr")}


def loses_paise(arguments, question):
    if re.search(r"\b(whole rupees?|nearest rupee|no decimals?|(?:0|1|zero|one) decimal(?: place)?s?)\b", question):
        return False
    if re.search(r"\b(in|to) (?:rupee )?(lakhs?|crores?|millions?|billions?)\b", question):
        return False
    scale = 0 if len(arguments) == 1 else integer(arguments[1])
    return scale is not None and scale < 2
