package com.example.orders.domain

data class OrderLine(val sku: String, val unitPriceCents: Long, val quantity: Int)

data class Order(val id: String, val lines: List<OrderLine>)
