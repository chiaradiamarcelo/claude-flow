package com.example.shop.db.migration

import org.flywaydb.core.api.migration.BaseJavaMigration
import org.flywaydb.core.api.migration.Context

private const val INDEX = "idx_invoices_issued_at"

// CONCURRENTLY cannot run inside a transaction, so this migration opts out of Flyway's
// and every statement autocommits. A failed earlier build leaves an INVALID index that
// IF NOT EXISTS would skip forever, so it is dropped first.
class V20261101090000__InvoicesIssuedAtIndex : BaseJavaMigration() {
    override fun canExecuteInTransaction() = false

    override fun migrate(context: Context) {
        context.connection.createStatement().use { statement ->
            val invalid = statement.executeQuery(
                "SELECT 1 FROM pg_index WHERE indexrelid = to_regclass('$INDEX') AND NOT indisvalid"
            ).use { it.next() }
            if (invalid) {
                statement.execute("DROP INDEX CONCURRENTLY $INDEX")
            }
            statement.execute("CREATE INDEX CONCURRENTLY IF NOT EXISTS $INDEX ON invoices (issued_at)")
        }
    }
}
