from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from itertools import accumulate
from random import Random

IST = timezone(timedelta(hours=5, minutes=30))
START = datetime(2025, 1, 1, tzinfo=IST)
END = datetime(2026, 7, 1, tzinfo=IST)
LAST_EVENT = END - timedelta(seconds=1)
DAY_COUNT = (END - START).days
PRODUCTS_PER_CATEGORY = 48


@dataclass(frozen=True)
class City:
    name: str
    state: str
    postal_prefix: int
    demand: int
    preferred_category: int
    cod_weight: int


CITIES = (
    City("Bengaluru", "Karnataka", 560, 19, 0, 9),
    City("Hyderabad", "Telangana", 500, 15, 0, 11),
    City("Pune", "Maharashtra", 411, 11, 4, 12),
    City("Mumbai", "Maharashtra", 400, 13, 1, 11),
    City("New Delhi", "Delhi", 110, 12, 1, 15),
    City("Chennai", "Tamil Nadu", 600, 8, 3, 13),
    City("Kolkata", "West Bengal", 700, 8, 7, 20),
    City("Ahmedabad", "Gujarat", 380, 6, 6, 19),
    City("Jaipur", "Rajasthan", 302, 6, 1, 24),
    City("Kochi", "Kerala", 682, 5, 2, 14),
    City("Lucknow", "Uttar Pradesh", 226, 5, 3, 24),
    City("Guwahati", "Assam", 781, 3, 5, 26),
)

CATEGORIES = (
    ("Electronics", ("USB-C Hub", "Wireless Mouse", "Earbuds", "Power Bank"), 499, 7999),
    ("Apparel", ("Cotton T-Shirt", "Kurta", "Joggers", "Linen Shirt"), 299, 2499),
    ("Home and Kitchen", ("Insulated Bottle", "Desk Lamp", "Storage Set", "Frying Pan"), 249, 3999),
    ("Grocery", ("Tea Blend", "Dry Fruit Mix", "Coffee Beans", "Spice Set"), 99, 1199),
    ("Beauty", ("Face Wash", "Sunscreen", "Moisturizer", "Shampoo"), 199, 1599),
    ("Sports and Fitness", ("Yoga Mat", "Resistance Band", "Dumbbell Set", "Training Gloves"), 299, 4999),
    ("Stationery", ("Desk Notebook", "Pen Set", "Drawing Pad", "Desk Organizer"), 99, 1099),
    ("Books", ("Short Story Collection", "Cookbook", "Travel Guide", "Puzzle Book"), 149, 1599),
)

FIRST_NAMES = ("Aditi", "Kabir", "Maya", "Ravi", "Leela", "Nikhil", "Sara", "Ira", "Arjun", "Meera")
LAST_NAMES = ("Rao", "Sen", "Menon", "Gupta", "Khan", "Iyer", "Shah", "Das", "Joshi", "Reddy")
MONTH_WEIGHTS = {1: 1.16, 3: 1.08, 7: 1.20, 10: 1.45, 11: 1.32, 12: 1.18}
METHODS = ("upi", "card", "wallet", "cod")


@dataclass(frozen=True)
class Product:
    id: int
    sku: str
    name: str
    category: str
    price_paise: int


@dataclass(frozen=True)
class Address:
    id: int
    city: City
    postal_code: str


@dataclass(frozen=True)
class Customer:
    id: int
    name: str
    signup_day: int
    shopping_weight: int
    preferred_category: int
    addresses: tuple[Address, ...]


@dataclass(frozen=True)
class Campaign:
    start_day: int
    end_day: int
    category: int


@dataclass(frozen=True)
class OrderItem:
    product_id: int
    quantity: int
    unit_price_paise: int


@dataclass(frozen=True)
class Payment:
    method: str
    status: str
    amount_paise: int
    attempted_at: datetime
    captured_at: datetime | None = None


@dataclass(frozen=True)
class Order:
    id: int
    customer_id: int
    address_id: int
    ordered_at: datetime
    status: str
    items: tuple[OrderItem, ...]
    payments: tuple[Payment, ...]


class SyntheticMarketplace:
    def __init__(self, seed: int, order_count: int):
        if order_count < 1:
            raise ValueError("Order count must be positive.")
        self.order_count = order_count
        rng = Random(seed)
        self.products = tuple(_products(rng))
        self.customers = tuple(_customers(rng, max(1, order_count * 2 // 5)))
        self.campaigns = {}
        for city, window in zip(rng.sample(CITIES, 4), (90, 205, 320, 440), strict=True):
            start = window + rng.randrange(24)
            self.campaigns[city] = Campaign(start, start + rng.randrange(18, 36), rng.randrange(len(CATEGORIES)))
        self._order_seed = rng.getrandbits(64)

    def orders(self) -> Iterator[Order]:
        rng = Random(self._order_seed)
        active = sorted(self.customers, key=lambda customer: customer.signup_day)
        signup_days = [customer.signup_day for customer in active]
        customer_weights = list(accumulate(customer.shopping_weight for customer in active))
        days = [START + timedelta(days=index) for index in range(DAY_COUNT)]
        campaign_days = {day for campaign in self.campaigns.values() for day in range(campaign.start_day, campaign.end_day)}
        date_weights = [
            MONTH_WEIGHTS.get(day.month, 1) * (1.16 if day.weekday() >= 5 else 1) * (1.22 if index in campaign_days else 1)
            for index, day in enumerate(days)
        ]
        minutes = sorted(
            day * 1440 + (rng.randrange(540, 1380) if rng.random() < 0.80 else rng.randrange(1440))
            for day in rng.choices(range(DAY_COUNT), weights=date_weights, k=self.order_count)
        )

        for order_id, minute in enumerate(minutes, start=1):
            day = minute // 1440
            active_count = bisect_right(signup_days, day)
            index = bisect_right(customer_weights, rng.randrange(customer_weights[active_count - 1]), hi=active_count)
            customer = active[index]
            address = customer.addresses[1] if len(customer.addresses) > 1 and rng.random() < 0.28 else customer.addresses[0]
            ordered_at = START + timedelta(minutes=minute)
            method = rng.choices(METHODS, (54, 28, 8, address.city.cod_weight))[0]
            recent = day >= DAY_COUNT - 8
            status = rng.choices(
                ("delivered", "cancelled", "placed"), (79, 6, 15) if recent else (94, 6, 0),
            )[0]
            if status == "delivered" and method == "cod" and LAST_EVENT - ordered_at < timedelta(days=1):
                status = "placed"
            items = self._cart(rng, customer, address.city, day, ordered_at.month)
            total = sum(item.quantity * item.unit_price_paise for item in items)
            yield Order(order_id, customer.id, address.id, ordered_at, status, items,
                        _payments(rng, method, total, ordered_at, status))

    def _cart(self, rng: Random, customer: Customer, city: City, day: int, month: int) -> tuple[OrderItem, ...]:
        weights = [24, 19, 14, 12, 9, 7, 8, 7]
        weights[customer.preferred_category] += 11
        weights[city.preferred_category] += 6
        campaign = self.campaigns.get(city)
        campaign_category = campaign.category if campaign and campaign.start_day <= day < campaign.end_day else None
        if campaign_category is not None:
            weights[campaign_category] += 14
        festive = month in (10, 11)
        if festive:
            weights[0] += 7
            weights[1] += 5
        line_count = rng.choices((1, 2, 3, 4, 5), (52, 27, 13, 6, 2))[0]
        selected = {}
        for index in rng.choices(range(len(CATEGORIES)), weights=weights, k=line_count):
            product = self.products[index * PRODUCTS_PER_CATEGORY + rng.randrange(PRODUCTS_PER_CATEGORY)]
            quantity = rng.choices((1, 2, 3, 4), (83, 12, 4, 1))[0]
            if product.id in selected:
                line = selected[product.id]
                selected[product.id] = OrderItem(product.id, line.quantity + quantity, line.unit_price_paise)
                continue
            discounts = (0, 5, 10, 15, 20, 30) if festive or index == campaign_category else (0, 0, 0, 5, 10, 15)
            price = product.price_paise * (100 - rng.choice(discounts)) // 100
            selected[product.id] = OrderItem(product.id, quantity, price)
        return tuple(selected.values())


def _products(rng: Random) -> Iterator[Product]:
    for index, (category, names, low, high) in enumerate(CATEGORIES):
        for variant in range(PRODUCTS_PER_CATEGORY):
            product_id = index * PRODUCTS_PER_CATEGORY + variant + 1
            name = f"{names[variant % len(names)]} · Series {variant // len(names) + 1:02d}"
            price = rng.randrange(low, high + 1) * 100 + rng.choice((0, 0, 50, 99))
            yield Product(product_id, f"QM-{product_id:05d}", name, category, price)


def _customers(rng: Random, count: int) -> Iterator[Customer]:
    cities = rng.choices(CITIES, weights=[city.demand * rng.uniform(0.68, 1.34) for city in CITIES], k=count)
    next_address_id = 1
    for customer_id, home in enumerate(cities, start=1):
        cities_for_customer = [home]
        if rng.random() < 0.24:
            cities_for_customer.append(rng.choice(CITIES) if rng.random() < 0.65 else home)
        addresses = tuple(
            Address(next_address_id + index, city, f"{city.postal_prefix}{rng.randrange(1, 260):03d}")
            for index, city in enumerate(cities_for_customer)
        )
        next_address_id += len(addresses)
        signup_day = rng.randrange(-90, 1) if customer_id == 1 or rng.random() < 0.72 else rng.randrange(1, 440)
        middle = f" {rng.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')}." if rng.random() < 0.8 else ""
        yield Customer(
            customer_id, f"{rng.choice(FIRST_NAMES)}{middle} {rng.choice(LAST_NAMES)}", signup_day,
            rng.choices((1, 4, 10), (65, 29, 6))[0], rng.randrange(len(CATEGORIES)), addresses,
        )


def _payments(rng: Random, method: str, total: int, ordered_at: datetime, status: str) -> tuple[Payment, ...]:
    if status == "cancelled":
        return (Payment(method, "failed", total, ordered_at),) if rng.random() < 0.68 else ()
    if status == "placed":
        return (Payment(method, "pending", total, ordered_at),)

    payments = []
    attempted_at = ordered_at
    if method != "cod" and rng.random() < 0.085:
        payments.append(Payment(rng.choice(METHODS[:3]), "failed", total, ordered_at))
        attempted_at += timedelta(seconds=rng.randrange(8, 31))
    if method in ("upi", "card") and rng.random() < 0.12:
        wallet_amount = total * rng.randrange(12, 46) // 100
        payments.append(Payment("wallet", "captured", wallet_amount, attempted_at, attempted_at))
        total -= wallet_amount
        attempted_at += timedelta(seconds=rng.randrange(3, 10))

    if method == "cod":
        hours_left = (LAST_EVENT - attempted_at) // timedelta(hours=1)
        delay = timedelta(hours=rng.randrange(24, min(120, hours_left) + 1))
    else:
        delay = timedelta(seconds=rng.randrange(1, 16))
    payments.append(Payment(method, "captured", total, attempted_at, attempted_at + delay))
    return tuple(payments)
