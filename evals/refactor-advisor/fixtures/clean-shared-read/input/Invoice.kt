package com.example.invoices.domain

import java.time.Instant

data class Invoice(val reference: String, val accountId: Long, val totalCents: Long, val issuedAt: Instant)
