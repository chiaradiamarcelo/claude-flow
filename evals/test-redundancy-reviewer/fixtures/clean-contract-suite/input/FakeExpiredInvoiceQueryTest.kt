package com.example.invoices.application

import java.time.Instant

class FakeExpiredInvoiceQueryTest : ExpiredInvoiceQueryContract() {
    private val fake = FakeExpiredInvoiceQuery()

    override fun createQuery(): ExpiredInvoiceQuery = fake

    override fun addInvoice(id: Long, issuedAt: Instant) = fake.seed(StoredInvoice(id, issuedAt))
}
