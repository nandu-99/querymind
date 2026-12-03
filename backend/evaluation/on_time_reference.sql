-- case: on_time_direct
SELECT a.city, round(100.0 * count(*) FILTER (WHERE s.delivered_at <= s.promised_delivery_at) / count(*), 2)
FROM marketplace.shipments s
JOIN marketplace.orders o ON o.id = s.order_id
JOIN marketplace.addresses a ON a.id = o.delivery_address_id
WHERE s.status = 'delivered' AND a.city IN ('Kochi', 'New Delhi')
  AND s.delivered_at >= DATE '2026-03-01' AND s.delivered_at < DATE '2026-04-01'
GROUP BY a.city;

-- case: on_time_reply
SELECT a.city, round(100.0 * count(*) FILTER (WHERE s.delivered_at <= s.promised_delivery_at) / count(*), 2)
FROM marketplace.shipments s
JOIN marketplace.orders o ON o.id = s.order_id
JOIN marketplace.addresses a ON a.id = o.delivery_address_id
WHERE s.status = 'delivered' AND a.city IN ('Kochi', 'New Delhi')
  AND s.delivered_at >= DATE '2026-03-01' AND s.delivered_at < DATE '2026-04-01'
GROUP BY a.city;
