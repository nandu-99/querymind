SELECT order_id, SUM(amount_inr) AS captured_amount_inr
FROM marketplace.payments
WHERE status = 'captured'
GROUP BY order_id
HAVING COUNT(*) >= 2
ORDER BY order_id;
