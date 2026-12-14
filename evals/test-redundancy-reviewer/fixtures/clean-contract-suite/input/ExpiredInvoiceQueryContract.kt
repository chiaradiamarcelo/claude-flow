package com.example.invoices.application

import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import java.time.Instant

private const val AN_INVOICE_ID = 1L
private const val A_RECENT_INVOICE_ID = 3L

private val A_CUTOFF = Instant.parse("2019-03-01T00:00:00Z")
private val A_DAY_BEFORE_THE_CUTOFF = Instant.parse("2019-02-28T00:00:00Z")
private val A_DAY_AFTER_THE_CUTOFF = Instant.parse("2019-03-02T00:00:00Z")

abstract class ExpiredInvoiceQueryContract {
    private lateinit var query: ExpiredInvoiceQuery

    protected abstract fun createQuery(): ExpiredInvoiceQuery

    protected abstract fun addInvoice(id: Long, issuedAt: Instant)

    @BeforeEach
    fun createTheQuery() {
        query = createQuery()
    }

    @Test
    fun returns_an_invoice_issued_before_the_cutoff() {
        addInvoice(AN_INVOICE_ID, A_DAY_BEFORE_THE_CUTOFF)

        val expired = query.findIssuedBefore(A_CUTOFF)

        assertThat(expired).containsExactly(AN_INVOICE_ID)
    }

    @Test
    fun leaves_out_an_invoice_issued_after_the_cutoff() {
        addInvoice(AN_INVOICE_ID, A_DAY_BEFORE_THE_CUTOFF)
        addInvoice(A_RECENT_INVOICE_ID, A_DAY_AFTER_THE_CUTOFF)

        val expired = query.findIssuedBefore(A_CUTOFF)

        assertThat(expired).containsExactly(AN_INVOICE_ID)
    }

    @Test
    fun leaves_out_an_invoice_issued_at_the_cutoff_instant() {
        addInvoice(AN_INVOICE_ID, A_CUTOFF)

        val expired = query.findIssuedBefore(A_CUTOFF)

        assertThat(expired).isEmpty()
    }

    @Test
    fun returns_nothing_when_every_invoice_is_inside_the_window() {
        addInvoice(A_RECENT_INVOICE_ID, A_DAY_AFTER_THE_CUTOFF)

        val expired = query.findIssuedBefore(A_CUTOFF)

        assertThat(expired).isEmpty()
    }
}
