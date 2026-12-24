package com.example.shipping.domain.models.shipment

data class ShipmentStream(
    val streamId: String,
    val version: Int,
    val events: List<ShipmentEvent>,
)

data class ShipmentSummaryRow(
    val reference: String,
    val carrier: String,
    val status: String,
    val updatedAt: String,
)

data class StreamAppend(
    val streamId: String,
    val expectedVersion: Int,
    val events: List<ShipmentEvent>,
    val summary: ShipmentSummaryRow,
)

interface ShipmentStreamRepository {
    fun streamOf(reference: String): ShipmentStream

    fun append(change: StreamAppend)
}
