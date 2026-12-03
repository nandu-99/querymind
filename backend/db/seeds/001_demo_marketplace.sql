INSERT INTO marketplace.customers (id, name, created_at) VALUES
    (1, 'Ananya Rao', '2025-08-16 09:10+05:30'),
    (2, 'Rohan Patil', '2025-09-03 14:25+05:30'),
    (3, 'Kavya Shetty', '2025-07-21 18:40+05:30'),
    (4, 'Ishaan Reddy', '2025-09-23 11:05+05:30'),
    (5, 'Meera Nair', '2025-08-02 16:55+05:30'),
    (6, 'Neha Joshi', '2025-09-18 20:20+05:30'),
    (7, 'Arjun Menon', '2025-09-28 13:10+05:30'),
    (8, 'Sana Khan', '2025-08-26 10:15+05:30');

INSERT INTO marketplace.addresses (id, customer_id, city, state, postal_code) VALUES
    (1, 1, 'Hyderabad', 'Telangana', '500081'),
    (2, 1, 'Pune', 'Maharashtra', '411045'),
    (3, 2, 'Pune', 'Maharashtra', '411014'),
    (4, 3, 'Bengaluru', 'Karnataka', '560034'),
    (5, 4, 'Hyderabad', 'Telangana', '500032'),
    (6, 5, 'Bengaluru', 'Karnataka', '560066'),
    (7, 6, 'Pune', 'Maharashtra', '411038'),
    (8, 7, 'Hyderabad', 'Telangana', '500072'),
    (9, 8, 'Bengaluru', 'Karnataka', '560102');

INSERT INTO marketplace.products (id, sku, name, category) VALUES
    (1, 'EL-001', 'Wireless Mouse', 'Electronics'),
    (2, 'EL-002', 'USB-C Hub', 'Electronics'),
    (3, 'OF-001', 'Desk Notebook', 'Stationery'),
    (4, 'HM-001', 'Insulated Bottle', 'Home and Kitchen'),
    (5, 'EL-003', 'Bluetooth Speaker', 'Electronics'),
    (6, 'EL-004', 'Braided USB-C Cable', 'Electronics'),
    (7, 'AP-001', 'Cotton T-Shirt', 'Apparel'),
    (8, 'HM-002', 'Desk Lamp', 'Home and Kitchen');

INSERT INTO marketplace.orders (id, customer_id, delivery_address_id, ordered_at, status) VALUES
    (1, 1, 1, '2025-10-01 09:12+05:30', 'delivered'),
    (2, 2, 3, '2025-10-02 17:40+05:30', 'delivered'),
    (3, 3, 4, '2025-10-03 11:25+05:30', 'delivered'),
    (4, 4, 5, '2025-10-03 15:15+05:30', 'cancelled'),
    (5, 5, 6, '2025-10-06 14:05+05:30', 'delivered'),
    (6, 6, 7, '2025-10-07 09:30+05:30', 'delivered'),
    (7, 7, 8, '2025-10-08 18:50+05:30', 'delivered'),
    (8, 8, 9, '2025-10-09 13:18+05:30', 'delivered'),
    (9, 1, 2, '2025-10-11 20:12+05:30', 'delivered'),
    (10, 1, 1, '2025-10-12 16:45+05:30', 'delivered'),
    (11, 2, 3, '2025-10-13 10:20+05:30', 'placed'),
    (12, 3, 4, '2025-10-14 19:00+05:30', 'delivered'),
    (13, 4, 5, '2025-10-15 12:05+05:30', 'delivered'),
    (14, 5, 6, '2025-10-15 16:15+05:30', 'delivered'),
    (15, 6, 7, '2025-10-17 08:35+05:30', 'delivered'),
    (16, 7, 8, '2025-10-18 13:20+05:30', 'delivered'),
    (17, 8, 9, '2025-10-18 17:30+05:30', 'delivered'),
    (18, 1, 2, '2025-10-19 18:37+05:30', 'delivered'),
    (19, 1, 1, '2025-10-20 11:48+05:30', 'delivered'),
    (20, 2, 3, '2025-10-22 21:00+05:30', 'delivered'),
    (21, 3, 4, '2025-10-24 10:55+05:30', 'delivered'),
    (22, 4, 5, '2025-10-26 15:20+05:30', 'delivered'),
    (23, 5, 6, '2025-10-28 09:45+05:30', 'delivered'),
    (24, 6, 7, '2025-10-29 12:10+05:30', 'delivered');

INSERT INTO marketplace.order_items (order_id, line_number, product_id, quantity, unit_price_inr) VALUES
    (1, 1, 1, 1, 1000.00),
    (1, 2, 2, 1, 750.00),
    (1, 3, 3, 1, 250.00),
    (2, 1, 5, 1, 1500.00),
    (3, 1, 4, 1, 700.00),
    (4, 1, 5, 1, 1800.00),
    (5, 1, 2, 1, 1250.00),
    (6, 1, 6, 2, 450.00),
    (6, 2, 3, 1, 350.00),
    (7, 1, 7, 1, 650.00),
    (8, 1, 5, 1, 2100.00),
    (8, 2, 2, 1, 750.00),
    (9, 1, 1, 1, 900.00),
    (10, 1, 8, 1, 950.00),
    (11, 1, 6, 1, 600.00),
    (12, 1, 5, 1, 2300.00),
    (13, 1, 6, 1, 399.00),
    (14, 1, 3, 2, 225.00),
    (15, 1, 1, 1, 749.00),
    (16, 1, 2, 1, 1599.00),
    (17, 1, 7, 2, 549.00),
    (18, 1, 4, 1, 850.00),
    (19, 1, 5, 1, 2499.00),
    (20, 1, 8, 1, 1299.00),
    (21, 1, 2, 1, 1499.00),
    (22, 1, 3, 1, 199.00),
    (23, 1, 1, 1, 1199.00),
    (24, 1, 7, 1, 799.00);

INSERT INTO marketplace.payments (order_id, method, status, amount_inr, attempted_at, captured_at)
SELECT
    seed.order_id,
    seed.method,
    seed.status,
    seed.amount_inr,
    orders.ordered_at + make_interval(mins => seed.attempt_minutes),
    orders.ordered_at + make_interval(mins => seed.capture_minutes)
FROM (VALUES
    (1, 'wallet', 'captured', 1200.00, 1, 1),
    (1, 'upi', 'captured', 800.00, 2, 2),
    (2, 'card', 'failed', 1500.00, 1, NULL),
    (2, 'upi', 'captured', 1500.00, 4, 4),
    (3, 'cod', 'captured', 700.00, 2880, 2880),
    (4, 'upi', 'failed', 1800.00, 1, NULL),
    (5, 'card', 'captured', 1250.00, 1, 2),
    (6, 'upi', 'captured', 1250.00, 1, 1),
    (7, 'upi', 'captured', 650.00, 1, 1),
    (8, 'wallet', 'captured', 300.00, 1, 1),
    (8, 'card', 'captured', 2550.00, 2, 3),
    (9, 'cod', 'captured', 900.00, 4320, 4320),
    (10, 'card', 'captured', 950.00, 1, 2),
    (11, 'card', 'pending', 600.00, 1, NULL),
    (12, 'upi', 'captured', 2300.00, 1, 1),
    (13, 'upi', 'captured', 399.00, 1, 1),
    (14, 'wallet', 'captured', 450.00, 1, 1),
    (15, 'card', 'captured', 749.00, 1, 2),
    (16, 'cod', 'captured', 1599.00, 5760, 5760),
    (17, 'upi', 'captured', 1098.00, 1, 1),
    (18, 'card', 'captured', 850.00, 1, 2),
    (19, 'upi', 'captured', 2499.00, 1, 1),
    (20, 'card', 'captured', 1299.00, 1, 2),
    (21, 'upi', 'captured', 1499.00, 1, 1),
    (22, 'wallet', 'captured', 199.00, 1, 1),
    (23, 'card', 'captured', 1199.00, 1, 2),
    (24, 'cod', 'captured', 799.00, 2880, 2880)
) AS seed (order_id, method, status, amount_inr, attempt_minutes, capture_minutes)
JOIN marketplace.orders AS orders ON orders.id = seed.order_id;

SELECT setval(pg_get_serial_sequence('marketplace.customers', 'id'), max(id)) FROM marketplace.customers;
SELECT setval(pg_get_serial_sequence('marketplace.addresses', 'id'), max(id)) FROM marketplace.addresses;
SELECT setval(pg_get_serial_sequence('marketplace.products', 'id'), max(id)) FROM marketplace.products;
SELECT setval(pg_get_serial_sequence('marketplace.orders', 'id'), max(id)) FROM marketplace.orders;
