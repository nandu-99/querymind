SELECT addresses.city, COUNT(*) AS delivered_order_count
FROM marketplace.orders AS orders
JOIN marketplace.addresses AS addresses ON addresses.id = orders.delivery_address_id
WHERE orders.status = 'delivered'
GROUP BY addresses.city
ORDER BY addresses.city;
