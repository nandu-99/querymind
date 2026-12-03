CREATE TABLE IF NOT EXISTS chat.business_definitions (
    id text PRIMARY KEY CHECK (id ~ '^[a-z0-9_]{1,80}$'),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
    meaning text NOT NULL CHECK (length(btrim(meaning)) BETWEEN 1 AND 1000),
    calculation text NOT NULL CHECK (length(btrim(calculation)) BETWEEN 1 AND 2000),
    grain text NOT NULL CHECK (length(btrim(grain)) BETWEEN 1 AND 500),
    reporting_date text NOT NULL CHECK (length(btrim(reporting_date)) BETWEEN 1 AND 500),
    related_tables text[] NOT NULL CHECK (cardinality(related_tables) BETWEEN 1 AND 11),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0)
);

CREATE UNIQUE INDEX IF NOT EXISTS business_definitions_name_idx ON chat.business_definitions (lower(name));
GRANT SELECT, INSERT, UPDATE ON chat.business_definitions TO querymind_chat;

INSERT INTO chat.business_definitions (id, name, meaning, calculation, grain, reporting_date, related_tables)
VALUES
    ('captured_payments', 'Captured payments',
     'Money successfully collected from customers, before refunds.',
     'Sum payments.amount_inr for payments with status = captured. Use a distinct set of qualifying orders or EXISTS when filtering by order items.',
     'Count each payment capture once. Split payments can produce several captures for one order.',
     'Use payments.captured_at for the reporting period in Asia/Kolkata.',
     ARRAY['payments', 'orders']),
    ('split_shipment_orders', 'Split-shipment orders',
     'Delivered orders fulfilled through more than one delivered shipment.',
     'For delivered orders, group delivered shipments by order_id and keep orders with at least two shipment IDs. Aggregate those orders by delivery city when requested.',
     'Count each qualifying order once after counting shipments per order.',
     'Use orders.ordered_at for order-placement periods in Asia/Kolkata.',
     ARRAY['orders', 'shipments', 'addresses']),
    ('on_time_delivery_rate', 'On-time delivery rate',
     'The share of delivered shipments that reached the customer by their promised time.',
     'Divide delivered shipments with delivered_at <= promised_delivery_at by all delivered shipments and multiply by 100.',
     'Count each delivered shipment once. A delivery exactly at its promised time is on time.',
     'Use shipments.delivered_at for the reporting period in Asia/Kolkata.',
     ARRAY['shipments', 'orders', 'addresses']),
    ('net_collected_payments', 'Net collected payments',
     'Customer payments collected after issued refunds.',
     'Sum captured payments and issued refunds separately, then subtract the refund total from the capture total. Use zero for an empty side.',
     'Count each capture and each refund transaction once. Aggregate before combining the two totals.',
     'For cash activity periods, use payments.captured_at and refunds.refunded_at in Asia/Kolkata.',
     ARRAY['payments', 'refunds', 'orders'])
ON CONFLICT (id) DO NOTHING;
