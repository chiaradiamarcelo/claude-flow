package com.example.orders.domain

interface OrderRepository {
    fun orderById(id: String): Order?
}
