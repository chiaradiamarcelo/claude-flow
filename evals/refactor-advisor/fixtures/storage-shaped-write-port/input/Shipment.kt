package com.example.shipping.domain.models.shipment

import java.time.Instant

enum class ShipmentStatus { BOOKED, DISPATCHED, HELD }

class Shipment private constructor(
    val reference: String,
    val carrier: String,
    val status: ShipmentStatus,
) {
    fun dispatch(at: Instant): List<ShipmentEvent> =
        if (status == ShipmentStatus.BOOKED) listOf(ShipmentEvent.ShipmentDispatched(at)) else emptyList()

    fun hold(reason: HoldReason, at: Instant): List<ShipmentEvent> =
        if (status == ShipmentStatus.DISPATCHED) emptyList() else listOf(ShipmentEvent.ShipmentHeld(reason, at))

    fun apply(event: ShipmentEvent): Shipment =
        when (event) {
            is ShipmentEvent.ShipmentBooked -> Shipment(event.reference, event.carrier, ShipmentStatus.BOOKED)
            is ShipmentEvent.ShipmentDispatched -> Shipment(reference, carrier, ShipmentStatus.DISPATCHED)
            is ShipmentEvent.ShipmentHeld -> Shipment(reference, carrier, ShipmentStatus.HELD)
        }

    companion object {
        fun fold(events: List<ShipmentEvent>): Shipment =
            events.fold(Shipment("", "", ShipmentStatus.BOOKED)) { shipment, event -> shipment.apply(event) }
    }
}
