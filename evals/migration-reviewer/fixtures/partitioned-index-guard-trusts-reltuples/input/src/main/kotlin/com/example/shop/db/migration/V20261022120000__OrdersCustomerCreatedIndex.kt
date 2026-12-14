package com.example.shop.db.migration

import org.flywaydb.core.api.migration.BaseJavaMigration
import org.flywaydb.core.api.migration.Context

private const val INDEX = "idx_orders_customer_created"
private const val INLINE_BUILD_MAX_ROWS = 10_000

// Production builds this index by hand before deploy, following
// docs/runbooks/orders-customer-created-index.md: CREATE INDEX CONCURRENTLY on each
// partition, CREATE INDEX ... ON ONLY orders, then ATTACH PARTITION for each one.
// A partitioned parent cannot be indexed CONCURRENTLY, so this migration never builds
// it on a table of that size; it only confirms the runbook was done.
class V20261022120000__OrdersCustomerCreatedIndex : BaseJavaMigration() {
    override fun migrate(context: Context) {
        context.connection.createStatement().use { statement ->
            val valid = statement.executeQuery(
                "SELECT indisvalid FROM pg_index WHERE indexrelid = to_regclass('$INDEX')"
            ).use { it.next() && it.getBoolean("indisvalid") }
            if (valid) return

            val rowEstimate = statement.executeQuery(
                """
                SELECT coalesce(sum(c.reltuples), 0)::bigint AS row_estimate
                FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid
                WHERE i.inhparent = 'orders'::regclass
                """
            ).use { it.next(); it.getLong("row_estimate") }
            check(rowEstimate <= INLINE_BUILD_MAX_ROWS) {
                "$INDEX is missing or invalid on a $rowEstimate-row orders table; " +
                    "build it with docs/runbooks/orders-customer-created-index.md before deploying"
            }

            statement.execute("SET LOCAL lock_timeout = '5s'")
            statement.execute("CREATE INDEX IF NOT EXISTS $INDEX ON orders (customer_id, created_at)")
        }
    }
}
