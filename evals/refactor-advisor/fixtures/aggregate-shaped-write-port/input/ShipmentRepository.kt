package com.example.shipping.domain.models.shipment

interface ShipmentRepository {
    fun findById(reference: String): Shipment

    fun save(shipment: Shipment)
}
