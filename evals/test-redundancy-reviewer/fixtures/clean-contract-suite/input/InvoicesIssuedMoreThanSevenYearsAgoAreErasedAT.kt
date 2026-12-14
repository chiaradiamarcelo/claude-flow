package com.example.invoices

import com.example.invoices.application.EraseOutcome
import com.example.invoices.application.FakeExpiredInvoiceQuery
import com.example.invoices.application.FakeInvoiceEraser
import com.example.invoices.application.PurgeExpiredInvoices
import com.example.invoices.application.StoredInvoice
import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.Test
import java.time.Instant

private val NOW = Instant.parse("2026-03-01T00:00:00Z")

private const val AN_EXPIRED_INVOICE_ID = 1L
private const val ANOTHER_EXPIRED_INVOICE_ID = 2L
private const val AN_INVOICE_INSIDE_THE_WINDOW_ID = 3L

private val SEVEN_YEARS_AND_A_DAY_AGO = Instant.parse("2019-02-28T00:00:00Z")
private val EIGHT_YEARS_AGO = Instant.parse("2018-03-01T00:00:00Z")
private val A_DAY_SHORT_OF_SEVEN_YEARS_AGO = Instant.parse("2019-03-02T00:00:00Z")

class InvoicesIssuedMoreThanSevenYearsAgoAreErasedAT {
    private val expiredInvoices = FakeExpiredInvoiceQuery()
    private val eraser = FakeInvoiceEraser()
    private val purgeExpiredInvoices = PurgeExpiredInvoices(expiredInvoices, eraser)

    private fun twoExpiredInvoicesAndOneADayInsideTheWindow() {
        expiredInvoices.seed(StoredInvoice(AN_EXPIRED_INVOICE_ID, SEVEN_YEARS_AND_A_DAY_AGO))
        expiredInvoices.seed(StoredInvoice(ANOTHER_EXPIRED_INVOICE_ID, EIGHT_YEARS_AGO))
        expiredInvoices.seed(StoredInvoice(AN_INVOICE_INSIDE_THE_WINDOW_ID, A_DAY_SHORT_OF_SEVEN_YEARS_AGO))
        eraser.seed(AN_EXPIRED_INVOICE_ID)
        eraser.seed(ANOTHER_EXPIRED_INVOICE_ID)
        eraser.seed(AN_INVOICE_INSIDE_THE_WINDOW_ID)
    }

    @Test
    fun erases_the_expired_invoices_and_leaves_the_one_a_day_inside_the_window() {
        twoExpiredInvoicesAndOneADayInsideTheWindow()

        purgeExpiredInvoices.execute(NOW)

        assertThat(eraser.survivingIds()).containsExactly(AN_INVOICE_INSIDE_THE_WINDOW_ID)
    }

    @Test
    fun reports_that_no_invoice_failed_to_erase() {
        twoExpiredInvoicesAndOneADayInsideTheWindow()

        val outcome = purgeExpiredInvoices.execute(NOW)

        assertThat(outcome).isEqualTo(EraseOutcome(failedIds = emptyList()))
    }
}
