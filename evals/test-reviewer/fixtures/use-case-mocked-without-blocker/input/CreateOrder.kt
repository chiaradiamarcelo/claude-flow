package com.example.orders.application.usecase

import com.example.orders.application.domain.Order
import com.example.orders.application.port.OrderIds
import com.example.orders.application.port.OrderRepository

private val SUPPORTED_CURRENCIES = setOf("USD", "EUR")

class UnsupportedCurrency(val currencyCode: String) : RuntimeException("Currency $currencyCode is not supported")

class CreateOrder(
    private val orders: OrderRepository,
    private val ids: OrderIds,
) {
    fun execute(amountCents: Long, currencyCode: String): String {
        if (currencyCode !in SUPPORTED_CURRENCIES) throw UnsupportedCurrency(currencyCode)
        val id = ids.next()
        orders.save(Order(id, amountCents, currencyCode))
        return id
    }
}
