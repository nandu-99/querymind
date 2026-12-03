import unittest
from collections import Counter
from datetime import timedelta

from querymind.synthetic import END, START, SyntheticMarketplace


class SyntheticMarketplaceTests(unittest.TestCase):
    def test_seed_reproduces_orders_and_changes_campaigns_between_snapshots(self):
        first = SyntheticMarketplace(1729, 500)
        replay = SyntheticMarketplace(1729, 500)
        other = SyntheticMarketplace(2718, 500)

        self.assertEqual(first.products, replay.products)
        self.assertEqual(first.customers, replay.customers)
        self.assertEqual(first.campaigns, replay.campaigns)
        self.assertEqual(list(first.orders()), list(replay.orders()))
        self.assertNotEqual(first.campaigns, other.campaigns)
        self.assertNotEqual(list(first.orders()), list(other.orders()))

    def test_order_rows_have_valid_addresses_timestamps_and_settlements(self):
        marketplace = SyntheticMarketplace(1729, 3_000)
        customers = {customer.id: customer for customer in marketplace.customers}
        products = {product.id: product for product in marketplace.products}
        orders = list(marketplace.orders())
        self.assertEqual(len(orders), 3_000)
        self.assertEqual([order.ordered_at for order in orders], sorted(order.ordered_at for order in orders))

        delivered_with_split_payment = 0
        recovered_after_failed_payment = 0
        cities = Counter()
        for order in orders:
            customer = customers[order.customer_id]
            address = next(address for address in customer.addresses if address.id == order.address_id)
            cities[address.city.name] += 1
            self.assertGreaterEqual(order.ordered_at, max(START, START + timedelta(days=customer.signup_day)))
            self.assertLess(order.ordered_at, END)
            self.assertEqual(len(order.items), len({item.product_id for item in order.items}))
            total = sum(item.quantity * item.unit_price_paise for item in order.items)
            captures = [payment for payment in order.payments if payment.status == "captured"]
            self.assertEqual(sum(payment.amount_paise for payment in captures),
                             total if order.status == "delivered" else 0)
            delivered_with_split_payment += len(captures) > 1
            for item in order.items:
                self.assertGreater(item.quantity, 0)
                self.assertLessEqual(item.unit_price_paise, products[item.product_id].price_paise)
            for payment in order.payments:
                self.assertGreater(payment.amount_paise, 0)
                self.assertGreaterEqual(payment.attempted_at, order.ordered_at)
                self.assertLess(payment.attempted_at, END)
                if payment.status == "captured":
                    self.assertGreaterEqual(payment.captured_at, payment.attempted_at)
                    self.assertLess(payment.captured_at, END)
                    if payment.method == "cod":
                        self.assertGreaterEqual(payment.captured_at - payment.attempted_at, timedelta(days=1))
                else:
                    self.assertIsNone(payment.captured_at)
            if captures and any(payment.status == "failed" for payment in order.payments):
                self.assertLess(order.payments[0].attempted_at, captures[0].captured_at)
                recovered_after_failed_payment += 1

        self.assertEqual(len(cities), 12)
        self.assertGreater(delivered_with_split_payment, 0)
        self.assertGreater(recovered_after_failed_payment, 0)
        self.assertEqual(set(Counter(order.status for order in orders)), {"delivered", "placed", "cancelled"})

    def test_single_order_can_be_generated(self):
        marketplace = SyntheticMarketplace(0, 1)
        self.assertEqual(len(list(marketplace.orders())), 1)
