package com.example.shipping.application

import com.example.shipping.domain.Zone
import com.example.shipping.domain.shippingFeeCents

data class Parcel(val orderId: String, val destination: Zone, val weightGrams: Int)

interface ParcelRepository {
    fun parcelForOrder(orderId: String): Parcel?
}

class ParcelNotFound(val orderId: String) : RuntimeException("No parcel for order $orderId")

class QuoteShipping(private val parcels: ParcelRepository) {
    fun execute(orderId: String): Long {
        val parcel = parcels.parcelForOrder(orderId) ?: throw ParcelNotFound(orderId)
        return shippingFeeCents(parcel.destination, parcel.weightGrams)
    }
}
