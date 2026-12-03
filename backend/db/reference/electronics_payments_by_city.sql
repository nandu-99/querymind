SELECT
    addresses.city AS delivery_city,
    SUM(payments.amount_inr) AS captured_amount_inr
FROM marketplace.payments AS payments
JOIN marketplace.orders AS orders ON orders.id = payments.order_id
JOIN marketplace.addresses AS addresses ON addresses.id = orders.delivery_address_id
WHERE payments.status = 'captured'
  AND EXISTS (
      SELECT 1
      FROM marketplace.order_items AS items
      JOIN marketplace.products AS products ON products.id = items.product_id
      WHERE items.order_id = orders.id
        AND products.category = 'Electronics'
  )
GROUP BY addresses.city
ORDER BY addresses.city;
