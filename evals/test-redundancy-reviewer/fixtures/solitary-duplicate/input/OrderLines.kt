package com.example.orders

import com.example.orders.domain.OrderLine

fun aLine(unitPriceCents: Long = 100, quantity: Int = 1, sku: String = "SKU-1") =
    OrderLine(sku = sku, unitPriceCents = unitPriceCents, quantity = quantity)
