import re

PERFORMANCE_COMPARISON = re.compile(
    r"\b(?:outperform\w*|(?:best|worst|top|highest|lowest|better)[ -]performing|"
    r"perform(?:ed|s|ing)?\s+(?:the\s+)?(?:better|worse|best|worst)|"
    r"(?:did|fare[ds]?)\s+(?:the\s+)?(?:better|worse|best|worst)|"
    r"(?:compare|rank)\b[^?!.]*\bperformance|"
    r"(?:best|worst|highest|lowest|better)\s+(?:\w+\s+){0,2}performance)\b",
)
METRIC = (
    r"(?:average\s+(?:order (?:value|size)|delivery time)|"
    r"(?:on[ -]time|late)[ -](?:delivery\s+)?(?:rate|percentage)|"
    r"(?:delivery|return|refund|cancellation|conversion|payment success)\s+(?:rate|percentage)|"
    r"(?:delivered|cancelled|completed|placed)\s+order\s+count|"
    r"(?:order|shipment|customer)\s+(?:count|volume)|number of (?:\w+\s+)?(?:orders|shipments|customers)|"
    r"(?:gross|net|captured)\s+(?:revenue|sales|payments|amount)|"
    r"net collected(?:\s+payments)?|merchandise value|units sold)"
)
ORDER_STATUS_COUNT = r"(?:delivered|cancelled|completed|placed)\s+orders"
NAMED_METRIC = re.compile(
    rf"\b(?:{METRIC}|(?:by|using|more|fewer)\s+{ORDER_STATUS_COUNT}|"
    rf"how many (?:\w+\s+)?(?:orders|shipments|customers))\b",
)
METRIC_REPLY = re.compile(
    rf"^(?:by\s+|(?:please\s+)?(?:use|compare by|let's use|go with|i mean)\s+)?"
    rf"(?:the\s+)?(?:{METRIC}|{ORDER_STATUS_COUNT})\b",
)
CONTINUATION = re.compile(r"^(?:and\b|what about\b|how about\b|same\b|now\b)|\b(?:instead|same metric)\b")
VAGUE_REPLY = re.compile(
    r"^(?:yes|sure|okay|ok|whatever(?:\s+you\s+(?:think|recommend))?|you decide|you choose|"
    r"(?:by\s+)?(?:overall\s+)?(?:business\s+)?performance)[.!?]*$",
)


def needs_performance_metric(question: str, previous_question: str | None) -> bool:
    text = normalize(question)
    if not PERFORMANCE_COMPARISON.search(text) or NAMED_METRIC.search(text):
        return False
    return not (previous_question and CONTINUATION.search(text) and NAMED_METRIC.search(normalize(previous_question)))


def is_metric_reply(question: str) -> bool:
    return METRIC_REPLY.match(normalize(question)) is not None


def is_vague_reply(question: str) -> bool:
    return VAGUE_REPLY.fullmatch(normalize(question)) is not None


def normalize(question: str) -> str:
    return " ".join(question.casefold().replace("’", "'").split())
