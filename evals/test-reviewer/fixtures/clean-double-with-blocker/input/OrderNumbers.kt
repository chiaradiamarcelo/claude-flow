package com.example.orders.infrastructure.ids

import org.springframework.jdbc.core.JdbcTemplate

class OrderNumbers(private val jdbc: JdbcTemplate) {
    fun next(): String = "ORD-" + jdbc.queryForObject("SELECT nextval('order_numbers')", Long::class.java)
}
