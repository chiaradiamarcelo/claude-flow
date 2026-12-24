package com.example.shipping.domain.models.shipment

import java.time.Instant

enum class ShipmentStatus { BOOKED, DISPATCHED, HELD }

class Shipment private constructor(
    val reference: String,
    val carrier: String,
    private var currentStatus: ShipmentStatus,
    private val version: Int,
) {
    private val recorded = mutableListOf<ShipmentEvent>()

    fun status(): ShipmentStatus = currentStatus

    fun dispatchOrHold(carrierAvailable: Boolean, at: Instant) {
        if (currentStatus != ShipmentStatus.BOOKED) return
        record(
            if (carrierAvailable) {
                ShipmentEvent.ShipmentDispatched(at)
            } else {
                ShipmentEvent.ShipmentHeld(HoldReason.CARRIER_UNAVAILABLE, at)
            },
        )
    }

    fun loadedVersion(): Int = version

    fun newEvents(): List<ShipmentEvent> = recorded.toList()

    private fun record(event: ShipmentEvent) {
        apply(event)
        recorded += event
    }

    private fun apply(event: ShipmentEvent) {
        check(event !is ShipmentEvent.ShipmentBooked && currentStatus == ShipmentStatus.BOOKED) {
            "Corrupt shipment history: ${event::class.simpleName} cannot follow $currentStatus"
        }
        currentStatus = when (event) {
            is ShipmentEvent.ShipmentDispatched -> ShipmentStatus.DISPATCHED
            is ShipmentEvent.ShipmentHeld -> ShipmentStatus.HELD
            is ShipmentEvent.ShipmentBooked -> error("Corrupt shipment history: ShipmentBooked after the first event")
        }
    }

    companion object {
        fun rebuiltFrom(history: List<ShipmentEvent>): Shipment {
            val first = history.firstOrNull()
            check(first is ShipmentEvent.ShipmentBooked) { "A shipment history starts with ShipmentBooked" }
            val shipment = Shipment(first.reference, first.carrier, ShipmentStatus.BOOKED, history.size)
            history.drop(1).forEach(shipment::apply)
            return shipment
        }
    }
}
