WITH delivered AS (
    SELECT COALESCE(SUM(si.quantity), 0) AS units
    FROM marketplace.shipment_items AS si
    JOIN marketplace.shipments AS s ON s.id = si.shipment_id AND s.order_id = si.order_id
    JOIN marketplace.order_items AS oi ON oi.order_id = si.order_id AND oi.line_number = si.line_number
    JOIN marketplace.products AS p ON p.id = oi.product_id
    WHERE s.status = 'delivered' AND p.category = 'Apparel'
), received AS (
    SELECT COALESCE(SUM(ri.quantity), 0) AS units
    FROM marketplace.return_items AS ri
    JOIN marketplace.returns AS r ON r.id = ri.return_id AND r.order_id = ri.order_id
    JOIN marketplace.order_items AS oi ON oi.order_id = ri.order_id AND oi.line_number = ri.line_number
    JOIN marketplace.products AS p ON p.id = oi.product_id
    WHERE r.status = 'received' AND p.category = 'Apparel'
)
SELECT ROUND(100.0 * received.units / NULLIF(delivered.units, 0), 2) AS return_rate_pct
FROM delivered CROSS JOIN received;
