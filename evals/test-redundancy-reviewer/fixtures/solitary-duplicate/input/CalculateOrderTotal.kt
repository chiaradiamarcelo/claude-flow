package com.example.orders.application

import com.example.orders.domain.OrderRepository
import com.example.orders.domain.totalOfLines

class OrderNotFound(val orderId: String) : RuntimeException("Order $orderId not found")

class CalculateOrderTotal(private val orders: OrderRepository) {
    fun execute(orderId: String): Long {
        val order = orders.orderById(orderId) ?: throw OrderNotFound(orderId)
        return totalOfLines(order.lines)
    }
}
