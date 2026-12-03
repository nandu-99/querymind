import re
from decimal import Decimal, InvalidOperation
from math import isfinite

from ..workflow import TurnEvent

CHART_REQUEST = re.compile(
    r"(?:(?:please )?(?:show|plot|chart|visualize|graph)(?: me)? (?:that|it|this|the (?:last |previous )?results?)"
    r"(?: (?:as|in|using) (?:a )?(?:grouped )?(?:(bar|line) )?(?:chart|graph))?"
    r"|(?:please )?(?:generate|make|draw|create|show)(?: me)? (?:a |the )?(?:(bar|line) )?(?:charts?|graphs?)"
    r"(?: (?:of|for|from) (?:that|it|this|the (?:last |previous )?results?))?"
    r"|(bar|line) (?:chart|graph))[.!?]*"
)


def requested_chart(question: str) -> str | None:
    match = CHART_REQUEST.fullmatch(" ".join(question.casefold().split()))
    if match:
        return next((kind for kind in match.groups() if kind), "bar")
    return None


def chart_from_result(kind: str, result: dict | None) -> TurnEvent:
    if not result or not result["rows"]:
        return TurnEvent("clarification", {"message": "Ask a question that returns data, then ask me to chart it."})

    columns, rows = result["columns"], result["rows"]
    numeric_columns = []
    for index, column in enumerate(columns):
        cells = [row[index] for row in rows if row[index] is not None]
        if cells and all(_is_number(cell) for cell in cells) and not column.endswith("_id"):
            numeric_columns.append(index)

    label_index = next((index for index in range(len(columns)) if index not in numeric_columns), 0)
    series = [index for index in numeric_columns if index != label_index][:4]
    if not series:
        return TurnEvent("clarification", {
            "message": "This result needs a category or time column and a numeric measure to make a chart.",
        })
    return TurnEvent("chart_ready", {
        "chart": {
            "kind": kind,
            "label_index": label_index,
            "series": series,
            "result": result,
        },
    })


def _is_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (str, float, int)):
        return False
    try:
        return isfinite(Decimal(str(value)))
    except InvalidOperation:
        return False
