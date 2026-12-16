package com.example.shipping.application

import com.example.shipping.domain.models.shipment.ShipmentRepository
import com.example.shipping.domain.models.shipment.ShipmentStatus
import java.time.Instant

fun interface CarrierAvailability {
    fun isAvailable(carrier: String): Boolean
}

class DispatchShipmentUseCase(
    private val shipments: ShipmentRepository,
    private val carriers: CarrierAvailability,
) {
    fun run(reference: String, now: Instant): Boolean {
        val shipment = shipments.findById(reference)

        shipment.dispatchOrHold(carriers.isAvailable(shipment.carrier), now)
        shipments.save(shipment)

        return shipment.status() == ShipmentStatus.DISPATCHED
    }
}
