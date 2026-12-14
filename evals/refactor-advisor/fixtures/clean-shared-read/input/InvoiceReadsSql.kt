package com.example.invoices.adapters

import com.example.invoices.domain.Invoice
import org.springframework.jdbc.core.simple.JdbcClient

sealed interface InvoiceScope {
    data object All : InvoiceScope

    data class Reference(val reference: String) : InvoiceScope
}

fun invoicesOfAccount(jdbc: JdbcClient, accountId: Long, scope: InvoiceScope = InvoiceScope.All): List<Invoice> {
    val byReference = scope as? InvoiceScope.Reference
    val sql = "SELECT reference, account_id, total_cents, issued_at FROM invoices WHERE account_id = :accountId" +
        if (byReference != null) " AND reference = :reference" else ""
    val statement = jdbc.sql(sql).param("accountId", accountId)
    val scoped = if (byReference != null) statement.param("reference", byReference.reference) else statement

    return scoped.query { rs, _ ->
        Invoice(
            reference = rs.getString("reference"),
            accountId = rs.getLong("account_id"),
            totalCents = rs.getLong("total_cents"),
            issuedAt = rs.getTimestamp("issued_at").toInstant(),
        )
    }.list()
}
