package com.example.orders.infrastructure.repository

import com.example.orders.application.domain.Order
import com.example.orders.application.port.OrderRepository
import org.springframework.jdbc.core.JdbcTemplate

class JdbcOrderRepository(private val jdbc: JdbcTemplate) : OrderRepository {

    override fun save(order: Order) {
        jdbc.update(
            "INSERT INTO orders (id, amount_cents, currency_code) VALUES (?, ?, ?)",
            order.id, order.amountCents, order.currencyCode,
        )
    }
}
