SELECT products.category, SUM(items.quantity * items.unit_price_inr) AS merchandise_value_inr
FROM marketplace.orders AS orders
JOIN marketplace.order_items AS items ON items.order_id = orders.id
JOIN marketplace.products AS products ON products.id = items.product_id
WHERE orders.status = 'delivered'
GROUP BY products.category
ORDER BY products.category;
