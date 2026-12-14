# shop-db

Owns the shop's Postgres schema. Flyway migrations live in `src/main/resources/db/migration`
(SQL) and `com.example.shop.db.migration` (Kotlin), and run when the service starts.

## Migrations

| Key | Value |
|---|---|
| Runner | Flyway 10 via Spring Boot: each versioned migration runs in its own transaction; a SQL file whose statements are all non-transactional (e.g. `CREATE INDEX CONCURRENTLY`) runs without one; `mixed=false` |
| Timeouts | the migrate role has `statement_timeout = 10min`; no `lock_timeout` |
| Hot tables | `orders` (HASH-partitioned on `customer_id`, 16 partitions, ~900M rows; every checkout writes it), `invoices` (~120M rows; written on every payment) |
| Small tables | `currencies`, `shipping_zones` |
| Runbooks | `docs/runbooks/` |
