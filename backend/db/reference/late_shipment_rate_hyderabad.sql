SELECT ROUND(
    100.0 * COUNT(*) FILTER (WHERE shipments.delivered_at > shipments.promised_delivery_at)
    / NULLIF(COUNT(*), 0), 2
) AS late_delivery_pct
FROM marketplace.shipments AS shipments
JOIN marketplace.orders AS orders ON orders.id = shipments.order_id
JOIN marketplace.addresses AS addresses ON addresses.id = orders.delivery_address_id
WHERE shipments.status = 'delivered' AND addresses.city = 'Hyderabad';
