package com.example.orders.application.port

import com.example.orders.application.domain.Order

interface OrderRepository {
    fun save(order: Order)
}
