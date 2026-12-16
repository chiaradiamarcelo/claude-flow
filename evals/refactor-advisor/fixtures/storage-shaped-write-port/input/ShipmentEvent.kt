package com.example.shipping.domain.models.shipment

import java.time.Instant

enum class HoldReason { ADDRESS_UNVERIFIED, CARRIER_UNAVAILABLE }

sealed interface ShipmentEvent {
    val at: Instant

    data class ShipmentBooked(val reference: String, val carrier: String, override val at: Instant) : ShipmentEvent

    data class ShipmentDispatched(override val at: Instant) : ShipmentEvent

    data class ShipmentHeld(val reason: HoldReason, override val at: Instant) : ShipmentEvent
}
