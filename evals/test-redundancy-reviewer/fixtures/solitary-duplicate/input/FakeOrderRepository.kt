package com.example.orders.application

import com.example.orders.domain.Order
import com.example.orders.domain.OrderRepository

class FakeOrderRepository : OrderRepository {
    private val orders = mutableMapOf<String, Order>()

    fun save(order: Order) {
        orders[order.id] = order
    }

    override fun orderById(id: String): Order? = orders[id]
}
