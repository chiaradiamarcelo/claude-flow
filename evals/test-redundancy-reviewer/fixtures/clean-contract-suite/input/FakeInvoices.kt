package com.example.invoices.application

import java.time.Instant

data class StoredInvoice(val id: Long, val issuedAt: Instant)

class FakeExpiredInvoiceQuery : ExpiredInvoiceQuery {
    private val invoices = mutableListOf<StoredInvoice>()

    fun seed(invoice: StoredInvoice) {
        invoices.add(invoice)
    }

    override fun findIssuedBefore(cutoff: Instant): List<Long> =
        invoices.filter { it.issuedAt < cutoff }.map { it.id }
}

class FakeInvoiceEraser : InvoiceEraser {
    private val surviving = mutableListOf<Long>()

    fun seed(id: Long) {
        surviving.add(id)
    }

    fun survivingIds(): List<Long> = surviving.toList()

    override fun eraseByIds(ids: List<Long>): EraseOutcome {
        surviving.removeAll(ids)
        return EraseOutcome(failedIds = emptyList())
    }
}
