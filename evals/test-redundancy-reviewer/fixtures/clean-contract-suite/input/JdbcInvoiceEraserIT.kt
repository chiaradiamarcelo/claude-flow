package com.example.invoices.adapters

import com.example.invoices.application.InvoiceEraser
import com.example.invoices.application.InvoiceEraserContract
import java.time.Instant

private val A_DAY_LONG_AGO = Instant.parse("2010-01-01T00:00:00Z")

class JdbcInvoiceEraserIT : InvoiceEraserContract() {
    override fun createEraser(): InvoiceEraser {
        InvoicesTable.empty()
        return JdbcInvoiceEraser(InvoicesTable.jdbc)
    }

    override fun addInvoice(id: Long) = InvoicesTable.insert(id, A_DAY_LONG_AGO)

    override fun survivingIds(): List<Long> = InvoicesTable.storedIds()
}
