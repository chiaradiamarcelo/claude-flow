package com.example.invoices.adapters

import com.example.invoices.application.ExpiredInvoiceQuery
import com.example.invoices.application.ExpiredInvoiceQueryContract
import java.time.Instant

class JdbcExpiredInvoiceQueryIT : ExpiredInvoiceQueryContract() {
    override fun createQuery(): ExpiredInvoiceQuery {
        InvoicesTable.empty()
        return JdbcExpiredInvoiceQuery(InvoicesTable.jdbc)
    }

    override fun addInvoice(id: Long, issuedAt: Instant) = InvoicesTable.insert(id, issuedAt)
}
