package com.example.shipping.application

import com.example.shipping.domain.models.shipment.HoldReason
import com.example.shipping.domain.models.shipment.Shipment
import com.example.shipping.domain.models.shipment.ShipmentStatus
import com.example.shipping.domain.models.shipment.ShipmentStreamRepository
import com.example.shipping.domain.models.shipment.ShipmentSummaryRow
import com.example.shipping.domain.models.shipment.StreamAppend
import java.time.Instant

fun interface CarrierAvailability {
    fun isAvailable(carrier: String): Boolean
}

class DispatchShipmentUseCase(
    private val streams: ShipmentStreamRepository,
    private val carriers: CarrierAvailability,
) {
    fun run(reference: String, now: Instant): Boolean {
        val stream = streams.streamOf(reference)
        val shipment = Shipment.fold(stream.events)

        val events =
            if (carriers.isAvailable(shipment.carrier)) {
                shipment.dispatch(now)
            } else {
                shipment.hold(HoldReason.CARRIER_UNAVAILABLE, now)
            }
        val after = events.fold(shipment) { current, event -> current.apply(event) }
        streams.append(
            StreamAppend(
                streamId = stream.streamId,
                expectedVersion = stream.version,
                events = events,
                summary = ShipmentSummaryRow(
                    reference = after.reference,
                    carrier = after.carrier,
                    status = after.status.name,
                    updatedAt = now.toString(),
                ),
            ),
        )

        return after.status == ShipmentStatus.DISPATCHED
    }
}
