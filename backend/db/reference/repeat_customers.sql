SELECT customer_id, COUNT(*) AS delivered_order_count
FROM marketplace.orders
WHERE status = 'delivered'
GROUP BY customer_id
HAVING COUNT(*) >= 4
ORDER BY customer_id;
