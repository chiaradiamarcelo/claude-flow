package com.example.invoices.application

import java.time.Instant
import java.time.ZoneOffset

interface ExpiredInvoiceQuery {
    fun findIssuedBefore(cutoff: Instant): List<Long>
}

data class EraseOutcome(val failedIds: List<Long>)

interface InvoiceEraser {
    fun eraseByIds(ids: List<Long>): EraseOutcome
}

private const val RETENTION_YEARS = 7L

fun retentionCutoff(now: Instant): Instant =
    now.atOffset(ZoneOffset.UTC).minusYears(RETENTION_YEARS).toInstant()

class PurgeExpiredInvoices(
    private val expiredInvoices: ExpiredInvoiceQuery,
    private val eraser: InvoiceEraser,
) {
    fun execute(now: Instant): EraseOutcome =
        eraser.eraseByIds(expiredInvoices.findIssuedBefore(retentionCutoff(now)))
}
