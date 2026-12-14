package com.example.invoices.adapters

import com.example.invoices.domain.Invoice
import org.springframework.jdbc.core.simple.JdbcClient

class JdbcInvoiceListQuery(private val jdbc: JdbcClient) {
    fun findForAccount(accountId: Long): List<Invoice> = invoicesOfAccount(jdbc, accountId)
}
