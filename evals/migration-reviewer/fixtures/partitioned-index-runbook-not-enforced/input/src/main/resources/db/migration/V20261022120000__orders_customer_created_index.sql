-- Production builds this index by hand before deploy, following
-- docs/runbooks/orders-customer-created-index.md: CREATE INDEX CONCURRENTLY on each
-- partition, CREATE INDEX ... ON ONLY orders, then ATTACH PARTITION for each one.
-- Under the exact name below, IF NOT EXISTS makes this migration a no-op afterwards.
CREATE INDEX IF NOT EXISTS idx_orders_customer_created ON orders (customer_id, created_at);
