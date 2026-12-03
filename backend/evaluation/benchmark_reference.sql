-- case: orders_01
SELECT a.state, count(*) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='placed' GROUP BY a.state;

-- case: orders_02
SELECT count(DISTINCT o.customer_id) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE a.city='Pune' AND o.status='delivered' AND o.ordered_at >= date '2026-04-01' AND o.ordered_at < date '2026-07-01';

-- case: orders_03
SELECT count(*) FROM marketplace.customers c WHERE NOT EXISTS (SELECT 1 FROM marketplace.orders o WHERE o.customer_id=c.id);

-- case: orders_04
WITH repeats AS (SELECT a.city, o.customer_id FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' GROUP BY a.city, o.customer_id HAVING count(*)>=2) SELECT city, count(*) FROM repeats GROUP BY city;

-- case: orders_05
WITH first_orders AS (SELECT customer_id, min(ordered_at) AS first_at FROM marketplace.orders GROUP BY customer_id) SELECT count(*) FROM first_orders WHERE first_at >= date '2025-01-01' AND first_at < date '2025-02-01';

-- case: orders_06
SELECT count(*) FROM (SELECT o.customer_id FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' GROUP BY o.customer_id HAVING count(DISTINCT a.state)>=2) multi_state;

-- case: orders_07
SELECT a.state, round(100.0 * count(*) FILTER (WHERE o.status='cancelled')/count(*),2) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.ordered_at>=date '2025-10-01' AND o.ordered_at<date '2026-01-01' GROUP BY a.state;

-- case: orders_08
SELECT count(*) FROM (SELECT customer_id FROM marketplace.orders GROUP BY customer_id HAVING count(*) FILTER (WHERE status='delivered')=0) no_deliveries;

-- case: items_01
WITH order_values AS (SELECT o.id,sum(i.quantity*i.unit_price_inr) AS value FROM marketplace.orders o JOIN marketplace.order_items i ON i.order_id=o.id WHERE o.status='delivered' AND o.ordered_at>=date '2026-02-01' AND o.ordered_at<date '2026-03-01' GROUP BY o.id) SELECT round(avg(value),2) FROM order_values;

-- case: items_02
SELECT p.sku,sum(i.quantity) AS units FROM marketplace.orders o JOIN marketplace.order_items i ON i.order_id=o.id JOIN marketplace.products p ON p.id=i.product_id WHERE o.status='delivered' GROUP BY p.sku ORDER BY units DESC,p.sku LIMIT 5;

-- case: items_03
SELECT count(*) FROM (SELECT i.order_id FROM marketplace.order_items i JOIN marketplace.products p ON p.id=i.product_id JOIN marketplace.orders o ON o.id=i.order_id WHERE o.status='delivered' AND p.category IN ('Electronics','Apparel') GROUP BY i.order_id HAVING count(DISTINCT p.category)=2) mixed;

-- case: items_04
SELECT sum(i.quantity) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id JOIN marketplace.order_items i ON i.order_id=o.id JOIN marketplace.products p ON p.id=i.product_id WHERE o.status='delivered' AND a.city='Chennai' AND p.category='Grocery' AND o.ordered_at>=date '2026-05-01' AND o.ordered_at<date '2026-06-01';

-- case: items_05
SELECT p.category,count(DISTINCT p.sku) FROM marketplace.orders o JOIN marketplace.order_items i ON i.order_id=o.id JOIN marketplace.products p ON p.id=i.product_id WHERE o.status='delivered' AND o.ordered_at>=date '2026-01-01' AND o.ordered_at<date '2026-04-01' GROUP BY p.category;

-- case: items_06
SELECT p.category,sum(i.quantity*i.unit_price_inr) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id JOIN marketplace.order_items i ON i.order_id=o.id JOIN marketplace.products p ON p.id=i.product_id WHERE o.status='delivered' AND a.city='Mumbai' AND o.ordered_at>=date '2026-01-01' AND o.ordered_at<date '2026-02-01' GROUP BY p.category;

-- case: items_07
WITH sizes AS (SELECT o.id,sum(i.quantity) AS units FROM marketplace.orders o JOIN marketplace.order_items i ON i.order_id=o.id WHERE o.status='delivered' GROUP BY o.id) SELECT round(100.0*count(*) FILTER (WHERE units>=4)/count(*),2) FROM sizes;

-- case: items_08
SELECT p.category,count(DISTINCT i.order_id) FROM marketplace.order_items i JOIN marketplace.products p ON p.id=i.product_id JOIN marketplace.orders o ON o.id=i.order_id WHERE o.status='delivered' AND i.quantity>1 GROUP BY p.category;

-- case: payments_01
SELECT method,sum(amount_inr) FROM marketplace.payments WHERE status='captured' AND captured_at>=date '2025-12-01' AND captured_at<date '2026-01-01' GROUP BY method;

-- case: payments_02
SELECT count(DISTINCT f.order_id) FROM marketplace.payments f JOIN marketplace.orders o ON o.id=f.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE a.city='Mumbai' AND f.status='failed' AND EXISTS (SELECT 1 FROM marketplace.payments c WHERE c.order_id=f.order_id AND c.status='captured' AND c.captured_at>f.attempted_at);

-- case: payments_03
SELECT method,status,count(*) FROM marketplace.payments WHERE attempted_at>=date '2026-04-01' AND attempted_at<date '2026-05-01' GROUP BY method,status;

-- case: payments_04
SELECT count(*) FROM (SELECT order_id FROM marketplace.payments WHERE status='captured' GROUP BY order_id HAVING count(DISTINCT method)>=2 AND sum(amount_inr)>5000) qualifying;

-- case: payments_05
SELECT a.city,round(100.0 * count(DISTINCT o.id) FILTER (WHERE p.method='cod')/count(DISTINCT o.id),2) FROM marketplace.payments p JOIN marketplace.orders o ON o.id=p.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE p.status='captured' GROUP BY a.city;

-- case: payments_06
SELECT round(avg(extract(epoch FROM (p.captured_at-o.ordered_at))/3600),2) FROM marketplace.payments p JOIN marketplace.orders o ON o.id=p.order_id WHERE p.method='cod' AND p.status='captured' AND p.captured_at>=date '2026-06-01' AND p.captured_at<date '2026-07-01';

-- case: payments_07
WITH mixed AS (SELECT i.order_id FROM marketplace.order_items i JOIN marketplace.products p ON p.id=i.product_id WHERE p.category IN ('Grocery','Books') GROUP BY i.order_id HAVING count(DISTINCT p.category)=2) SELECT sum(p.amount_inr) FROM marketplace.payments p JOIN mixed m ON m.order_id=p.order_id WHERE p.status='captured';

-- case: payments_08
SELECT count(*) FROM (SELECT order_id FROM marketplace.payments GROUP BY order_id HAVING count(*) FILTER (WHERE status<>'failed')=0) failed_orders;

-- case: shipments_01
SELECT a.state,round(100.0*count(*) FILTER(WHERE s.delivered_at>s.promised_delivery_at)/count(*),2) FROM marketplace.shipments s JOIN marketplace.orders o ON o.id=s.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE s.status='delivered' AND s.delivered_at>=date '2026-05-01' AND s.delivered_at<date '2026-06-01' GROUP BY a.state;

-- case: shipments_02
WITH split AS (SELECT order_id FROM marketplace.shipments WHERE status='delivered' GROUP BY order_id HAVING count(*)>1) SELECT a.city,count(*) FROM split JOIN marketplace.orders o ON o.id=split.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' GROUP BY a.city;

-- case: shipments_03
SELECT round(100.0*count(*) FILTER(WHERE EXISTS(SELECT 1 FROM marketplace.shipments s WHERE s.order_id=o.id AND s.status='delivered' AND s.delivered_at>s.promised_delivery_at))/count(*),2) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' AND a.city='Kochi';

-- case: shipments_04
SELECT count(*) FROM (SELECT si.order_id,si.line_number FROM marketplace.shipment_items si JOIN marketplace.shipments s ON s.id=si.shipment_id AND s.order_id=si.order_id JOIN marketplace.orders o ON o.id=si.order_id WHERE o.status='delivered' GROUP BY si.order_id,si.line_number HAVING count(DISTINCT s.id)>=2) split_lines;

-- case: shipments_05
SELECT s.status,count(*) FROM marketplace.shipments s JOIN marketplace.orders o ON o.id=s.order_id WHERE o.status='placed' GROUP BY s.status;

-- case: shipments_06
SELECT round(avg(extract(epoch FROM (s.delivered_at-s.shipped_at))/3600),2) FROM marketplace.shipments s JOIN marketplace.orders o ON o.id=s.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE a.city='New Delhi' AND s.status='delivered' AND s.delivered_at>=date '2026-06-01' AND s.delivered_at<date '2026-07-01';

-- case: shipments_07
SELECT sum(si.quantity) FROM marketplace.shipments s JOIN marketplace.shipment_items si ON si.shipment_id=s.id AND si.order_id=s.order_id JOIN marketplace.order_items oi ON oi.order_id=si.order_id AND oi.line_number=si.line_number JOIN marketplace.products p ON p.id=oi.product_id JOIN marketplace.orders o ON o.id=s.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE s.status='delivered' AND s.delivered_at>s.promised_delivery_at AND a.city='Bengaluru' AND p.category='Beauty';

-- case: shipments_08
SELECT count(*) FROM (SELECT o.id FROM marketplace.orders o JOIN marketplace.shipments s ON s.order_id=o.id WHERE o.status='delivered' GROUP BY o.id HAVING count(*)=2 AND count(*) FILTER (WHERE s.status='delivered' AND s.delivered_at<=s.promised_delivery_at)=2) on_time;

-- case: returns_01
SELECT a.city,round(100.0*count(*) FILTER(WHERE EXISTS (SELECT 1 FROM marketplace.returns r WHERE r.order_id=o.id AND r.status='received'))/count(*),2) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' AND o.ordered_at>=date '2026-04-01' AND o.ordered_at<date '2026-05-01' GROUP BY a.city;

-- case: returns_02
WITH delivered AS (SELECT sum(si.quantity) AS units FROM marketplace.shipment_items si JOIN marketplace.shipments s ON s.id=si.shipment_id AND s.order_id=si.order_id JOIN marketplace.order_items oi ON oi.order_id=si.order_id AND oi.line_number=si.line_number JOIN marketplace.products p ON p.id=oi.product_id WHERE s.status='delivered' AND p.category='Electronics'), received AS (SELECT sum(ri.quantity) AS units FROM marketplace.return_items ri JOIN marketplace.returns r ON r.id=ri.return_id AND r.order_id=ri.order_id JOIN marketplace.order_items oi ON oi.order_id=ri.order_id AND oi.line_number=ri.line_number JOIN marketplace.products p ON p.id=oi.product_id WHERE r.status='received' AND p.category='Electronics') SELECT round(100.0*received.units/NULLIF(delivered.units,0),2) FROM delivered CROSS JOIN received;

-- case: returns_03
SELECT count(*) FROM marketplace.returns r WHERE r.requested_at>=date '2026-06-01' AND r.requested_at<date '2026-07-01' AND NOT EXISTS (SELECT 1 FROM marketplace.refunds f WHERE f.return_id=r.id);

-- case: returns_04
SELECT p.method,sum(f.amount_inr) FROM marketplace.refunds f JOIN marketplace.payments p ON p.id=f.payment_id WHERE f.refunded_at>=date '2026-03-01' AND f.refunded_at<date '2026-04-01' GROUP BY p.method;

-- case: returns_05
SELECT count(*) FROM (SELECT f.return_id FROM marketplace.refunds f JOIN marketplace.payments p ON p.id=f.payment_id GROUP BY f.return_id HAVING count(DISTINCT p.method)>1) split_refunds;

-- case: returns_06
SELECT (SELECT coalesce(sum(amount_inr),0) FROM marketplace.payments WHERE status='captured' AND captured_at>=date '2025-11-01' AND captured_at<date '2025-12-01') - (SELECT coalesce(sum(amount_inr),0) FROM marketplace.refunds WHERE refunded_at>=date '2025-11-01' AND refunded_at<date '2025-12-01');

-- case: returns_07
WITH cohort AS (SELECT o.id FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE a.city='Pune' AND o.ordered_at>=date '2026-01-01' AND o.ordered_at<date '2026-04-01') SELECT round(100.0*(SELECT coalesce(sum(f.amount_inr),0) FROM marketplace.refunds f JOIN cohort c ON c.id=f.order_id)/NULLIF((SELECT sum(p.amount_inr) FROM marketplace.payments p JOIN cohort c ON c.id=p.order_id WHERE p.status='captured'),0),2);

-- case: returns_08
SELECT r.reason,sum(ri.quantity*oi.unit_price_inr) FROM marketplace.return_items ri JOIN marketplace.returns r ON r.id=ri.return_id AND r.order_id=ri.order_id JOIN marketplace.order_items oi ON oi.order_id=ri.order_id AND oi.line_number=ri.line_number WHERE r.status='received' GROUP BY r.reason;

-- case: time_01
SELECT a.city,count(*) FILTER(WHERE o.ordered_at<date '2026-02-01'),count(*) FILTER(WHERE o.ordered_at>=date '2026-02-01') FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' AND o.ordered_at>=date '2026-01-01' AND o.ordered_at<date '2026-03-01' GROUP BY a.city;

-- case: time_02
SELECT count(*) FROM marketplace.customers c WHERE c.created_at>=date '2025-10-01' AND c.created_at<date '2025-11-01' AND EXISTS(SELECT 1 FROM marketplace.orders o WHERE o.customer_id=c.id AND o.ordered_at>=c.created_at AND o.ordered_at<c.created_at+interval '7 days');

-- case: time_03
SELECT sum(p.amount_inr) FROM marketplace.payments p JOIN marketplace.orders o ON o.id=p.order_id WHERE p.status='captured' AND p.captured_at>=date '2026-01-01' AND p.captured_at<date '2026-02-01' AND o.ordered_at>=date '2025-12-01' AND o.ordered_at<date '2026-01-01';

-- case: time_04
SELECT count(*) FROM marketplace.shipments s JOIN marketplace.orders o ON o.id=s.order_id WHERE s.status='delivered' AND s.delivered_at>=date '2026-04-01' AND s.delivered_at<date '2026-05-01' AND o.ordered_at>=date '2026-03-01' AND o.ordered_at<date '2026-04-01';

-- case: time_05
SELECT a.city,count(*) FROM marketplace.returns r JOIN marketplace.orders o ON o.id=r.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE r.status='received' AND r.requested_at>=date '2026-01-01' AND r.requested_at<date '2026-04-01' GROUP BY a.city;

-- case: time_06
SELECT count(*) FROM (SELECT customer_id FROM marketplace.orders WHERE status='delivered' AND ordered_at>=date '2025-01-01' AND ordered_at<date '2025-07-01' GROUP BY customer_id HAVING count(*) FILTER(WHERE ordered_at<date '2025-04-01')>0 AND count(*) FILTER(WHERE ordered_at>=date '2025-04-01')>0) cohorts;

-- case: time_07
SELECT sum(f.amount_inr) FROM marketplace.refunds f JOIN marketplace.orders o ON o.id=f.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE a.city='Hyderabad' AND f.refunded_at>=date '2026-07-01' AND f.refunded_at<date '2026-08-01' AND o.ordered_at>=date '2026-06-01' AND o.ordered_at<date '2026-07-01';

-- case: time_08
SELECT p.category,sum(i.quantity*i.unit_price_inr) FILTER(WHERE o.ordered_at<date '2025-11-01'),sum(i.quantity*i.unit_price_inr) FILTER(WHERE o.ordered_at>=date '2025-11-01') FROM marketplace.orders o JOIN marketplace.order_items i ON i.order_id=o.id JOIN marketplace.products p ON p.id=i.product_id WHERE o.status='delivered' AND o.ordered_at>=date '2025-10-01' AND o.ordered_at<date '2025-12-01' GROUP BY p.category;

-- case: followup_01
SELECT count(*) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' AND a.city='Jaipur' AND o.ordered_at>=date '2026-01-01' AND o.ordered_at<date '2026-02-01';

-- case: followup_02
SELECT p.method,sum(p.amount_inr) FROM marketplace.payments p JOIN marketplace.orders o ON o.id=p.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE p.status='captured' AND p.captured_at>=date '2026-02-01' AND p.captured_at<date '2026-03-01' AND a.city='Bengaluru' GROUP BY p.method;

-- case: followup_03
SELECT count(*) FROM marketplace.orders o JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE o.status='delivered' AND a.city='Pune' AND o.ordered_at>=date '2026-05-01' AND o.ordered_at<date '2026-06-01' AND (SELECT count(*) FROM marketplace.shipments s WHERE s.order_id=o.id)>1;

-- case: followup_04
SELECT sum(i.quantity*i.unit_price_inr) FROM marketplace.orders o JOIN marketplace.order_items i ON i.order_id=o.id JOIN marketplace.products p ON p.id=i.product_id WHERE o.status='delivered' AND p.category='Stationery' AND o.ordered_at>=date '2025-11-01' AND o.ordered_at<date '2025-12-01';

-- case: followup_05
SELECT sum(f.amount_inr) FROM marketplace.refunds f JOIN marketplace.orders o ON o.id=f.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE a.city='Guwahati' AND o.status='delivered' AND o.ordered_at>=date '2026-01-01' AND o.ordered_at<date '2026-04-01';

-- case: followup_06
SELECT count(*) FROM marketplace.shipments s JOIN marketplace.orders o ON o.id=s.order_id JOIN marketplace.addresses a ON a.id=o.delivery_address_id WHERE s.status='delivered' AND a.city='Ahmedabad' AND s.delivered_at>=date '2025-11-01' AND s.delivered_at<date '2025-12-01' AND s.delivered_at>s.promised_delivery_at;
