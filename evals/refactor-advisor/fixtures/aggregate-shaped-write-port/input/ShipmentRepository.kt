package com.example.shipping.domain.models.shipment

class ShipmentNotFound(val reference: String) : RuntimeException("Shipment $reference does not exist")

class ShipmentChangedConcurrently(val reference: String) :
    RuntimeException("Shipment $reference changed while it was being dispatched")

interface ShipmentRepository {
    fun findById(reference: String): Shipment

    fun save(shipment: Shipment)
}
