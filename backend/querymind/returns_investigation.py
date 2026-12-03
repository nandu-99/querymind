import re
from calendar import month_name
from dataclasses import dataclass
from datetime import date, timedelta

from psycopg.sql import Literal

from .catalog import CatalogSnapshot

MONTHS = {name.casefold(): number for number, name in enumerate(month_name) if number}
WINDOW = re.compile(
    r"\b(?P<month>" + "|".join(MONTHS) + r")\s+(?P<year>\d{4})\b|"
    r"\b(?:from|between)\s+(?P<start>\d{4}-\d{2}-\d{2})\s+(?:through|to|and)\s+"
    r"(?P<end>\d{4}-\d{2}-\d{2})\b",
)
RANKING = re.compile(r"^(?:which (?:delivery )?city (?:had|has) the highest order return rate|"
                     r"(?:find|show) the (?:delivery )?city with the highest order return rate)\b")
BREAKDOWN = re.compile(r"^(?:which (?:product )?categories (?:contributed the most|had the most) returned units|"
                       r"(?:show|break down) returned units by (?:product )?category)\b")
REFERENCE = re.compile(r"\b(?:there|that city|the winning city)\b")
TABLES = {"addresses", "orders", "returns", "return_items", "order_items", "products"}


class ReturnsDataUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class ReturnsInvestigation:
    start: date
    end: date
    city: str | None = None
    clarification: str | None = None
    choices: tuple[str, ...] = ()

    def scope(self, rows=()) -> dict:
        cities = self.choices
        if not self.clarification:
            cities = (self.city,) if self.city else tuple(row[0] for row in rows)
        return {"start": self.start.isoformat(), "end": self.end.isoformat(),
                "cities": cities, "awaiting_city": self.clarification is not None}

    def sql(self) -> str:
        cohort = f"o.ordered_at >= DATE '{self.start.isoformat()}' AND o.ordered_at < DATE '{self.end.isoformat()}'"
        if self.city is None:
            return f"""
                WITH city_rates AS (
                    SELECT a.city,
                           100.0 * COUNT(*) FILTER (WHERE EXISTS (
                               SELECT 1 FROM marketplace.returns r
                               WHERE r.order_id = o.id AND r.status = 'received'
                           )) / COUNT(*) AS rate
                    FROM marketplace.orders o
                    JOIN marketplace.addresses a ON a.id = o.delivery_address_id
                    WHERE o.status = 'delivered' AND {cohort}
                    GROUP BY a.city
                ), ranked AS (
                    SELECT city, rate, RANK() OVER (ORDER BY rate DESC) AS position FROM city_rates
                )
                SELECT city, ROUND(rate, 2) AS order_return_rate_pct
                FROM ranked WHERE position = 1 ORDER BY city
            """
        city = Literal(self.city).as_string()
        return f"""
            SELECT p.category, SUM(ri.quantity) AS returned_units
            FROM marketplace.orders o
            JOIN marketplace.addresses a ON a.id = o.delivery_address_id
            JOIN marketplace.returns r ON r.order_id = o.id
            JOIN marketplace.return_items ri ON ri.return_id = r.id AND ri.order_id = r.order_id
            JOIN marketplace.order_items oi ON oi.order_id = ri.order_id AND oi.line_number = ri.line_number
            JOIN marketplace.products p ON p.id = oi.product_id
            WHERE o.status = 'delivered' AND r.status = 'received'
              AND a.city = {city} AND {cohort}
            GROUP BY p.category ORDER BY returned_units DESC, p.category
        """


def window_bounds(question: str) -> tuple[date, date] | None:
    matches = list(WINDOW.finditer(question))
    if len(matches) != 1:
        return None
    match = matches[0]
    if match["start"]:
        try:
            start, end = date.fromisoformat(match["start"]), date.fromisoformat(match["end"])
            return (start, end + timedelta(days=1)) if start <= end else None
        except (ValueError, OverflowError):
            return None
    year, month = int(match["year"]), MONTHS[match["month"]]
    if year < 1 or year >= 9999:
        return None
    return date(year, month, 1), date(year + (month == 12), month % 12 + 1, 1)


def resolve_returns(
    question: str, catalog: CatalogSnapshot | None, previous: dict | None,
) -> ReturnsInvestigation | None:
    if catalog is None:
        return None
    text = " ".join(question.casefold().split()).rstrip(".?!")
    ranking = RANKING.match(text)
    breakdown = BREAKDOWN.match(text)
    if not TABLES <= catalog.tables:
        if ranking or breakdown:
            raise ReturnsDataUnavailable(
                "This database does not have the returns data needed for this investigation. Connect a full marketplace snapshot.",
            )
        return None
    dates = window_bounds(text)
    if ranking:
        if dates and WINDOW.sub("", text[ranking.end():]).strip() in {"in", "for", "during", ""}:
            return ReturnsInvestigation(*dates)
        return None

    cities = tuple(city for city in catalog.cities if re.search(rf"(?<!\w){re.escape(city.casefold())}(?!\w)", text))
    if len(cities) > 1:
        return None
    city_reply = previous and previous["awaiting_city"] and len(cities) == 1 and re.fullmatch(
        rf"(?:(?:use|go with) )?{re.escape(cities[0].casefold())}", text,
    )
    if not city_reply:
        if breakdown is None or (WINDOW.search(text) and dates is None):
            return None
        rest = REFERENCE.sub("", WINDOW.sub("", text[breakdown.end():]))
        for city in cities:
            rest = re.sub(rf"(?<!\w){re.escape(city.casefold())}(?!\w)", "", rest)
        if re.sub(r"\b(?:in|for|during|instead|or|and)\b", "", rest).strip(" ,"):
            return None
    if previous and (city_reply or REFERENCE.search(text)):
        dates = dates or (date.fromisoformat(previous["start"]), date.fromisoformat(previous["end"]))
        cities = cities or tuple(city for city in previous["cities"] if city in catalog.cities)
    if dates is None:
        return None
    if len(cities) == 1:
        return ReturnsInvestigation(*dates, city=cities[0])
    if len(cities) > 1:
        choices = " or ".join(cities)
        return ReturnsInvestigation(*dates, clarification=f"Which delivery city should I investigate, {choices}?", choices=cities)
    if previous and REFERENCE.search(text):
        return ReturnsInvestigation(*dates, clarification="Which delivery city should I investigate for that month?")
    return None
