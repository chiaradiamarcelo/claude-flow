package com.example.invoices.adapters

import com.example.invoices.domain.Invoice
import org.springframework.jdbc.core.simple.JdbcClient

private data class InvoiceListRow(val reference: String, val accountId: Long, val totalCents: Long, val issuedAt: java.time.Instant)

class JdbcInvoiceListQuery(private val jdbc: JdbcClient) {
    fun findForAccount(accountId: Long): List<Invoice> =
        jdbc.sql("SELECT i.reference, i.account_id, i.total_cents, i.issued_at ${invoicesOfAccount()}")
            .param("accountId", accountId)
            .query { rs, _ ->
                InvoiceListRow(
                    rs.getString("reference"),
                    rs.getLong("account_id"),
                    rs.getLong("total_cents"),
                    rs.getTimestamp("issued_at").toInstant(),
                )
            }
            .list()
            .map { row -> Invoice(row.reference, row.accountId, row.totalCents, row.issuedAt) }
}
