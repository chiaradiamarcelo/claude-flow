package com.example.invoices.application

class FakeInvoiceEraserTest : InvoiceEraserContract() {
    private val fake = FakeInvoiceEraser()

    override fun createEraser(): InvoiceEraser = fake

    override fun addInvoice(id: Long) = fake.seed(id)

    override fun survivingIds(): List<Long> = fake.survivingIds()
}
