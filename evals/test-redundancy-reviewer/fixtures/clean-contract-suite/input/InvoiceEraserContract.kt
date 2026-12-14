package com.example.invoices.application

import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test

private const val AN_INVOICE_ID = 1L
private const val ANOTHER_INVOICE_ID = 2L
private const val AN_INVOICE_ID_NOBODY_STORED = 99L

abstract class InvoiceEraserContract {
    private lateinit var eraser: InvoiceEraser

    protected abstract fun createEraser(): InvoiceEraser

    protected abstract fun addInvoice(id: Long)

    protected abstract fun survivingIds(): List<Long>

    @BeforeEach
    fun createTheEraser() {
        eraser = createEraser()
    }

    @Test
    fun erases_the_invoices_it_is_given() {
        addInvoice(AN_INVOICE_ID)

        eraser.eraseByIds(listOf(AN_INVOICE_ID))

        assertThat(survivingIds()).isEmpty()
    }

    @Test
    fun leaves_an_invoice_it_was_not_given() {
        addInvoice(AN_INVOICE_ID)
        addInvoice(ANOTHER_INVOICE_ID)

        eraser.eraseByIds(listOf(AN_INVOICE_ID))

        assertThat(survivingIds()).containsExactly(ANOTHER_INVOICE_ID)
    }

    @Test
    fun reports_no_failure_when_every_invoice_it_was_given_is_erased() {
        addInvoice(AN_INVOICE_ID)

        val outcome = eraser.eraseByIds(listOf(AN_INVOICE_ID))

        assertThat(outcome).isEqualTo(EraseOutcome(failedIds = emptyList()))
    }

    @Test
    fun reports_no_failure_when_an_invoice_it_was_given_is_already_gone() {
        val outcome = eraser.eraseByIds(listOf(AN_INVOICE_ID_NOBODY_STORED))

        assertThat(outcome).isEqualTo(EraseOutcome(failedIds = emptyList()))
    }
}
