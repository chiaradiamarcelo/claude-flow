package com.example.invoices.adapters

import com.example.invoices.domain.Invoice
import org.springframework.jdbc.core.simple.JdbcClient

class JdbcInvoiceDetailQuery(private val jdbc: JdbcClient) {
    fun findForAccount(reference: String, accountId: Long): Invoice? =
        invoicesOfAccount(jdbc, accountId, InvoiceScope.Reference(reference)).firstOrNull()
}
