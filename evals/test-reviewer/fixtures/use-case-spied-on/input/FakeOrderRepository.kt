package com.example.orders.fakes

import com.example.orders.application.domain.Order
import com.example.orders.application.port.OrderRepository

class FakeOrderRepository : OrderRepository {
    private val orders = mutableListOf<Order>()
    private var failure: RuntimeException? = null

    fun failWith(error: RuntimeException) {
        failure = error
    }

    override fun save(order: Order) {
        failure?.let { throw it }
        orders.add(order)
    }

    fun all(): List<Order> = orders.toList()
}
