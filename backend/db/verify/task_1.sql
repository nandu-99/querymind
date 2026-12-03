DO $$
BEGIN
    IF EXISTS (
        WITH expected (delivery_city, captured_amount_inr) AS (
            VALUES
                ('Bengaluru', 9098.00),
                ('Hyderabad', 6497.00),
                ('Pune', 4399.00)
        )
        (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual_electronics_payments)
        UNION ALL
        (SELECT * FROM actual_electronics_payments EXCEPT ALL SELECT * FROM expected)
    ) THEN
        RAISE EXCEPTION 'Electronics payments by city differ from the verified totals';
    END IF;

    IF EXISTS (
        WITH item_totals AS (
            SELECT order_id, SUM(quantity * unit_price_inr) AS subtotal
            FROM marketplace.order_items
            GROUP BY order_id
        ),
        payment_totals AS (
            SELECT order_id, SUM(amount_inr) AS captured
            FROM marketplace.payments
            WHERE status = 'captured'
            GROUP BY order_id
        )
        SELECT 1
        FROM marketplace.orders AS orders
        LEFT JOIN item_totals ON item_totals.order_id = orders.id
        LEFT JOIN payment_totals ON payment_totals.order_id = orders.id
        WHERE subtotal IS NULL
           OR COALESCE(captured, 0) <> CASE WHEN orders.status = 'delivered' THEN subtotal ELSE 0 END
    ) THEN
        RAISE EXCEPTION 'Seeded item subtotals and captured payments do not reconcile';
    END IF;
END
$$;

SELECT *
FROM actual_electronics_payments
ORDER BY delivery_city;
