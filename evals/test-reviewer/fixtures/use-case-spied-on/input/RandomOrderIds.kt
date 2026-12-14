package com.example.orders.infrastructure.ids

import com.example.orders.application.port.OrderIds
import java.util.UUID

class RandomOrderIds : OrderIds {
    override fun next(): String = UUID.randomUUID().toString()
}
