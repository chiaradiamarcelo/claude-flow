package com.example.invoices.adapters

import com.example.invoices.application.EraseOutcome
import com.example.invoices.application.ExpiredInvoiceQuery
import com.example.invoices.application.InvoiceEraser
import org.springframework.jdbc.core.simple.JdbcClient
import java.sql.Timestamp
import java.time.Instant

class JdbcExpiredInvoiceQuery(private val jdbc: JdbcClient) : ExpiredInvoiceQuery {
    override fun findIssuedBefore(cutoff: Instant): List<Long> =
        jdbc.sql("SELECT id FROM invoices WHERE issued_at < :cutoff")
            .param("cutoff", Timestamp.from(cutoff))
            .query(Long::class.java)
            .list()
}

class JdbcInvoiceEraser(private val jdbc: JdbcClient) : InvoiceEraser {
    override fun eraseByIds(ids: List<Long>): EraseOutcome {
        jdbc.sql("DELETE FROM invoices WHERE id = ANY(:ids)")
            .param("ids", ids.toTypedArray())
            .update()
        return EraseOutcome(failedIds = emptyList())
    }
}
