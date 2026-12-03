from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from random import Random

from .synthetic import END

OBSERVED_BEFORE = END + timedelta(days=14)
METROS = {"Bengaluru", "Hyderabad", "Mumbai", "New Delhi", "Pune", "Chennai", "Kolkata"}


@dataclass(frozen=True)
class OrderLine:
    number: int
    quantity: int
    price_paise: int
    category: str


@dataclass(frozen=True)
class Capture:
    id: int
    method: str
    amount_paise: int
    captured_at: datetime


@dataclass(frozen=True)
class SourceOrder:
    id: int
    status: str
    ordered_at: datetime
    city: str
    lines: tuple[OrderLine, ...]
    captures: tuple[Capture, ...]


@dataclass(frozen=True)
class Shipment:
    id: int
    status: str
    promised_at: datetime
    shipped_at: datetime | None
    delivered_at: datetime | None
    items: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class Refund:
    payment_id: int
    amount_paise: int
    refunded_at: datetime


@dataclass(frozen=True)
class Return:
    requested_at: datetime
    received_at: datetime | None
    reason: str
    items: tuple[tuple[int, int, int], ...]
    refunds: tuple[Refund, ...]


def simulate_order(rng: Random, order: SourceOrder) -> tuple[tuple[Shipment, ...], Return | None]:
    if order.status == "cancelled":
        return (), None
    units = [line.number for line in order.lines for _ in range(line.quantity)]
    groups = [units]
    if len(units) > 1 and rng.random() < 0.20:
        rng.shuffle(units)
        cut = rng.randrange(1, len(units))
        groups = [units[:cut], units[cut:]]

    metro = order.city in METROS
    cod = next((capture for capture in order.captures if capture.method == "cod"), None)
    final_delivery = None
    if order.status == "delivered":
        elapsed = timedelta(hours=rng.randrange(28, 119) if metro else rng.randrange(48, 166))
        final_delivery = cod.captured_at if cod else order.ordered_at + elapsed

    shipments = []
    for index, group in enumerate(groups):
        promised_at = order.ordered_at + timedelta(hours=rng.randrange(60, 135) if metro else rng.randrange(92, 167))
        delivered_at = None
        shipped_at = None
        if final_delivery is not None:
            delivered_at = final_delivery
            if index == 0 and len(groups) > 1:
                delivered_at = max(order.ordered_at + timedelta(hours=10), final_delivery - timedelta(hours=12))
            shipped_at = order.ordered_at + (delivered_at - order.ordered_at) / 3
            state = "delivered"
        elif rng.random() < 0.36:
            shipped_at = order.ordered_at + timedelta(hours=rng.randrange(6, 33))
            state = "in_transit"
        else:
            state = "preparing"
        shipments.append(Shipment(2 * order.id + index, state, promised_at, shipped_at, delivered_at,
                                  tuple(sorted(Counter(group).items()))))

    returned = _simulate_return(rng, order, shipments) if final_delivery is not None else None
    return tuple(shipments), returned


def _simulate_return(rng: Random, order: SourceOrder, shipments: list[Shipment]) -> Return | None:
    apparel = any(line.category == "Apparel" for line in order.lines)
    if rng.random() >= (0.15 if apparel else 0.081):
        return None

    units = [(shipment.id, number) for shipment in shipments for number, quantity in shipment.items
             for _ in range(quantity)]
    chosen = units if len(units) == 1 or rng.random() < 0.24 else rng.sample(units, rng.randrange(1, len(units)))
    selected_shipments = {shipment_id for shipment_id, _ in chosen}
    latest_delivery = max(shipment.delivered_at for shipment in shipments if shipment.id in selected_shipments)
    requested_at = latest_delivery + timedelta(hours=rng.randrange(24, 16 * 24))
    if requested_at >= OBSERVED_BEFORE:
        return None
    received_at = requested_at + timedelta(hours=rng.randrange(25, 170))
    if received_at >= OBSERVED_BEFORE:
        received_at = None

    reason = rng.choices(("fit", "damaged", "wrong_item", "changed_mind"), (55 if apparel else 0, 25, 15, 45))[0]
    items = tuple((shipment, line, quantity) for (shipment, line), quantity in sorted(Counter(chosen).items()))
    if received_at is None:
        return Return(requested_at, received_at, reason, items, ())

    price = {line.number: line.price_paise for line in order.lines}
    amount_due = sum(price[line] * quantity for _, line, quantity in items)
    last_capture = max((capture.captured_at for capture in order.captures), default=received_at)
    refunded_at = max(received_at, last_capture) + timedelta(hours=rng.randrange(12, 85))
    refunds = _allocate_refunds(order.captures, amount_due, refunded_at) if refunded_at < OBSERVED_BEFORE else ()
    return Return(requested_at, received_at, reason, items, refunds)


def _allocate_refunds(captures: tuple[Capture, ...], amount_due: int, refunded_at: datetime) -> tuple[Refund, ...]:
    refunds = []
    for capture in captures:
        amount = min(amount_due, capture.amount_paise)
        if amount > 0:
            refunds.append(Refund(capture.id, amount, refunded_at))
        amount_due -= amount
    if amount_due:
        raise ValueError("Returned items exceed the order's captured payments.")
    return tuple(refunds)
