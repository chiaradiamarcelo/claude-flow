package com.example.orders.application.usecase

import com.example.orders.application.domain.Order
import com.example.orders.application.port.OrderRepository
import com.example.orders.infrastructure.ids.OrderNumbers

private val SUPPORTED_CURRENCIES = setOf("USD", "EUR")

class UnsupportedCurrency(val currencyCode: String) : RuntimeException("Currency $currencyCode is not supported")

class CreateOrder(
    private val orders: OrderRepository,
    private val numbers: OrderNumbers,
) {
    fun execute(amountCents: Long, currencyCode: String): String {
        if (currencyCode !in SUPPORTED_CURRENCIES) throw UnsupportedCurrency(currencyCode)
        val id = numbers.next()
        orders.save(Order(id, amountCents, currencyCode))
        return id
    }
}
