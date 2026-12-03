WITH settings AS (
    SELECT %s::timestamptz AS observed_before
), shipped_lines AS (
    SELECT si.order_id, si.line_number, SUM(si.quantity) AS allocated,
           SUM(si.quantity) FILTER (WHERE s.status = 'delivered') AS delivered
    FROM marketplace.shipment_items AS si
    JOIN marketplace.shipments AS s ON s.id = si.shipment_id
    GROUP BY si.order_id, si.line_number
), returned_lines AS (
    SELECT shipment_id, order_id, line_number, SUM(quantity) AS returned
    FROM marketplace.return_items
    GROUP BY shipment_id, order_id, line_number
), merchandise AS (
    SELECT order_id, SUM(quantity * unit_price_inr) AS total
    FROM marketplace.order_items GROUP BY order_id
), return_totals AS (
    SELECT ri.return_id, SUM(ri.quantity * oi.unit_price_inr) AS value
    FROM marketplace.return_items AS ri
    JOIN marketplace.order_items AS oi USING (order_id, line_number)
    GROUP BY ri.return_id
), refund_totals AS (
    SELECT return_id, SUM(amount_inr) AS value FROM marketplace.refunds GROUP BY return_id
), refunded_payments AS (
    SELECT payment_id, SUM(amount_inr) AS value FROM marketplace.refunds GROUP BY payment_id
)
SELECT
    (SELECT count(*) FROM marketplace.orders) AS orders,
    (SELECT count(*) FROM marketplace.shipments) AS shipments,
    (SELECT count(*) FROM (SELECT order_id FROM marketplace.shipments GROUP BY order_id HAVING count(*) > 1) AS grouped)
        AS split_shipment_orders,
    (SELECT count(*) FROM marketplace.shipments WHERE delivered_at > promised_delivery_at) AS late_shipments,
    (SELECT count(*) FROM marketplace.returns) AS return_requests,
    (SELECT count(*) FROM marketplace.returns WHERE status = 'received') AS received_returns,
    (SELECT count(*) FROM marketplace.returns AS r JOIN return_totals AS rt ON rt.return_id = r.id
     JOIN merchandise AS m ON m.order_id = r.order_id WHERE rt.value < m.total) AS partial_returns,
    (SELECT count(*) FROM marketplace.returns AS r JOIN return_totals AS rt ON rt.return_id = r.id
     JOIN merchandise AS m ON m.order_id = r.order_id WHERE rt.value = m.total) AS full_returns,
    (SELECT count(*) FROM marketplace.refunds) AS refund_transactions,
    (SELECT count(*) FROM (SELECT return_id FROM marketplace.refunds GROUP BY return_id HAVING count(*) > 1) AS grouped)
        AS split_refunds,
    (SELECT COALESCE(SUM(amount_inr), 0) FROM marketplace.refunds) AS refunded_inr,
    (SELECT count(*) FROM marketplace.order_items AS oi JOIN marketplace.orders AS o ON o.id = oi.order_id
     LEFT JOIN shipped_lines AS sl USING (order_id, line_number)
     WHERE COALESCE(sl.allocated, 0) <> CASE WHEN o.status = 'cancelled' THEN 0 ELSE oi.quantity END
        OR COALESCE(sl.delivered, 0) <> CASE WHEN o.status = 'delivered' THEN oi.quantity ELSE 0 END)
        AS invalid_shipment_quantities,
    (SELECT count(*) FROM marketplace.shipments AS s JOIN marketplace.orders AS o ON o.id = s.order_id
     CROSS JOIN settings
     WHERE s.promised_delivery_at < o.ordered_at OR s.shipped_at < o.ordered_at
        OR s.shipped_at >= observed_before OR s.delivered_at >= observed_before
        OR NOT EXISTS (SELECT 1 FROM marketplace.shipment_items AS si WHERE si.shipment_id = s.id))
        AS invalid_shipments,
    (SELECT count(*) FROM returned_lines AS rl
     JOIN marketplace.shipment_items AS si USING (shipment_id, order_id, line_number)
     WHERE rl.returned > si.quantity)
        AS invalid_return_quantities,
    (SELECT count(*) FROM marketplace.returns AS r CROSS JOIN settings
     WHERE r.requested_at >= observed_before OR r.received_at >= observed_before
        OR NOT EXISTS (SELECT 1 FROM marketplace.return_items AS ri WHERE ri.return_id = r.id)
        OR EXISTS (
            SELECT 1 FROM marketplace.return_items AS ri JOIN marketplace.shipments AS s ON s.id = ri.shipment_id
            WHERE ri.return_id = r.id AND (s.delivered_at IS NULL OR s.delivered_at > r.requested_at)
        )) AS invalid_returns,
    (SELECT count(*) FROM refunded_payments AS rp JOIN marketplace.payments AS p ON p.id = rp.payment_id
     WHERE rp.value > p.amount_inr)
        AS over_refunded_payments,
    (SELECT count(*) FROM refund_totals AS ft JOIN return_totals AS rt USING (return_id)
     WHERE ft.value <> rt.value) AS invalid_refund_amounts,
    (SELECT count(*) FROM marketplace.refunds AS f JOIN marketplace.returns AS r ON r.id = f.return_id
     JOIN marketplace.payments AS p ON p.id = f.payment_id CROSS JOIN settings
     WHERE r.received_at IS NULL OR f.refunded_at < r.received_at
        OR f.refunded_at < p.captured_at OR f.refunded_at >= observed_before)
        AS invalid_refund_dates;
