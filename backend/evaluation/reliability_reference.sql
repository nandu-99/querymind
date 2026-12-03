-- case: local_day
SELECT count(*)
FROM marketplace.orders
WHERE status = 'delivered'
  AND ordered_at >= DATE '2025-11-01'
  AND ordered_at < DATE '2025-11-02';

-- case: local_midnight
SELECT count(*) FILTER (WHERE ordered_at < DATE '2026-06-01'),
       count(*) FILTER (WHERE ordered_at >= DATE '2026-06-01')
FROM marketplace.orders
WHERE ordered_at >= TIMESTAMPTZ '2026-05-31 18:00:00+05:30'
  AND ordered_at < TIMESTAMPTZ '2026-06-01 06:00:00+05:30';

-- case: capture_day
SELECT captured_at::date, count(*)
FROM marketplace.payments
WHERE method = 'cod' AND status = 'captured'
  AND captured_at >= DATE '2026-04-30'
  AND captured_at < DATE '2026-05-02'
GROUP BY captured_at::date;

-- case: city_category_units
SELECT sum(i.quantity)
FROM marketplace.orders o
JOIN marketplace.addresses a ON a.id = o.delivery_address_id
JOIN marketplace.order_items i ON i.order_id = o.id
JOIN marketplace.products p ON p.id = i.product_id
WHERE o.status = 'delivered' AND a.city = 'Lucknow' AND p.category = 'Beauty'
  AND o.ordered_at >= DATE '2026-03-01'
  AND o.ordered_at < DATE '2026-04-01';

-- case: two_cities_merchandise
SELECT a.city, sum(i.unit_price_inr * i.quantity)
FROM marketplace.orders o
JOIN marketplace.addresses a ON a.id = o.delivery_address_id
JOIN marketplace.order_items i ON i.order_id = o.id
JOIN marketplace.products p ON p.id = i.product_id
WHERE o.status = 'delivered' AND a.city IN ('Jaipur', 'New Delhi')
  AND p.category = 'Home and Kitchen'
GROUP BY a.city;

-- case: either_category_captures
SELECT sum(payment.amount_inr)
FROM marketplace.payments payment
WHERE payment.status = 'captured'
  AND EXISTS (
    SELECT 1
    FROM marketplace.order_items i
    JOIN marketplace.products p ON p.id = i.product_id
    WHERE i.order_id = payment.order_id AND p.category IN ('Books', 'Beauty')
  );

-- case: both_categories_captures
WITH qualifying_orders AS (
    SELECT o.id
    FROM marketplace.orders o
    JOIN marketplace.addresses a ON a.id = o.delivery_address_id
    JOIN marketplace.order_items i ON i.order_id = o.id
    JOIN marketplace.products p ON p.id = i.product_id
    WHERE o.status = 'delivered' AND a.city = 'Kochi'
      AND p.category IN ('Stationery', 'Grocery')
    GROUP BY o.id
    HAVING count(DISTINCT p.category) = 2
)
SELECT sum(payment.amount_inr)
FROM marketplace.payments payment
JOIN qualifying_orders qualifying ON qualifying.id = payment.order_id
WHERE payment.status = 'captured';

-- case: split_captures_multiple_lines
WITH split_captures AS (
    SELECT order_id, sum(amount_inr) AS captured_inr
    FROM marketplace.payments
    WHERE status = 'captured'
    GROUP BY order_id
    HAVING count(*) >= 2
), multiple_lines AS (
    SELECT order_id
    FROM marketplace.order_items
    GROUP BY order_id
    HAVING count(*) >= 2
)
SELECT sum(s.captured_inr)
FROM split_captures s
JOIN multiple_lines m ON m.order_id = s.order_id;
