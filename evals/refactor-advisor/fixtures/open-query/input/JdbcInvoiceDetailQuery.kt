package com.example.invoices.adapters

import com.example.invoices.domain.Invoice
import org.springframework.jdbc.core.simple.JdbcClient

private data class InvoiceDetailRow(val reference: String, val accountId: Long, val totalCents: Long, val issuedAt: java.time.Instant)

class JdbcInvoiceDetailQuery(private val jdbc: JdbcClient) {
    fun findForAccount(reference: String, accountId: Long): Invoice? =
        jdbc.sql("SELECT i.* ${invoicesOfAccount()} AND i.reference = :reference")
            .param("accountId", accountId)
            .param("reference", reference)
            .query { rs, _ ->
                InvoiceDetailRow(
                    rs.getString("reference"),
                    rs.getLong("account_id"),
                    rs.getLong("total_cents"),
                    rs.getTimestamp("issued_at").toInstant(),
                )
            }
            .optional()
            .map { row -> Invoice(row.reference, row.accountId, row.totalCents, row.issuedAt) }
            .orElse(null)
}
