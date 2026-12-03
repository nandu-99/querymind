DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'querymind_reader') THEN
        CREATE ROLE querymind_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA marketplace TO querymind_reader;
GRANT SELECT ON marketplace.customers, marketplace.addresses, marketplace.orders,
    marketplace.order_items, marketplace.products, marketplace.payments TO querymind_reader;
