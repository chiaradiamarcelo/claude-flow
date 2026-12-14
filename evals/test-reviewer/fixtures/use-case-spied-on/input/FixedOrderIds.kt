package com.example.orders.fakes

import com.example.orders.application.port.OrderIds

class FixedOrderIds(private val id: String) : OrderIds {
    override fun next(): String = id
}
