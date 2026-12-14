# Runbook: build idx_orders_customer_created without blocking checkout

Run from psql against production, one statement at a time (autocommit, no BEGIN).

1. For each partition P in 0..15:
   `CREATE INDEX CONCURRENTLY IF NOT EXISTS orders_part_P_customer_created ON orders_part_P (customer_id, created_at);`
   A failed build leaves an INVALID index: `DROP INDEX CONCURRENTLY` it and rerun.
2. `CREATE INDEX idx_orders_customer_created ON ONLY orders (customer_id, created_at);`
3. For each partition P in 0..15:
   `ALTER INDEX idx_orders_customer_created ATTACH PARTITION orders_part_P_customer_created;`
4. Confirm: `SELECT indisvalid FROM pg_index WHERE indexrelid = 'idx_orders_customer_created'::regclass;` returns `t`.
