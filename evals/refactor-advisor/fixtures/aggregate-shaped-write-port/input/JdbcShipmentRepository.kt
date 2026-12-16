package com.example.shipping.infrastructure.repository

import com.example.shipping.domain.models.shipment.HoldReason
import com.example.shipping.domain.models.shipment.Shipment
import com.example.shipping.domain.models.shipment.ShipmentEvent
import com.example.shipping.domain.models.shipment.ShipmentRepository
import org.springframework.jdbc.core.simple.JdbcClient
import org.springframework.transaction.support.TransactionTemplate
import java.sql.ResultSet
import java.sql.Timestamp

class JdbcShipmentRepository(
    private val jdbc: JdbcClient,
    private val transactions: TransactionTemplate,
) : ShipmentRepository {
    override fun findById(reference: String): Shipment {
        val history = jdbc
            .sql("SELECT type, reference, carrier, reason, at FROM shipment_events WHERE stream_id = :stream ORDER BY sequence")
            .param("stream", reference)
            .query { rs, _ -> eventOf(rs) }
            .list()
        return Shipment.rebuiltFrom(history)
    }

    override fun save(shipment: Shipment) {
        val unsaved = shipment.newEvents()
        if (unsaved.isEmpty()) return
        transactions.executeWithoutResult {
            appendEvents(shipment.reference, unsaved)
            jdbc.sql("UPDATE shipment_streams SET status = :status WHERE stream_id = :stream")
                .param("status", shipment.status().name)
                .param("stream", shipment.reference)
                .update()
            jdbc.sql(
                """
                INSERT INTO shipment_summaries (reference, carrier, status) VALUES (:reference, :carrier, :status)
                ON CONFLICT (reference) DO UPDATE SET carrier = EXCLUDED.carrier, status = EXCLUDED.status
                """,
            )
                .param("reference", shipment.reference)
                .param("carrier", shipment.carrier)
                .param("status", shipment.status().name)
                .update()
        }
    }

    private fun appendEvents(stream: String, events: List<ShipmentEvent>) {
        val last = jdbc.sql("SELECT coalesce(max(sequence), 0) FROM shipment_events WHERE stream_id = :stream")
            .param("stream", stream)
            .query(Long::class.java)
            .single()
        events.forEachIndexed { index, event ->
            jdbc.sql(
                """
                INSERT INTO shipment_events (stream_id, sequence, type, reference, carrier, reason, at)
                VALUES (:stream, :sequence, :type, :reference, :carrier, :reason, :at)
                """,
            )
                .param("stream", stream)
                .param("sequence", last + index + 1)
                .param("type", event::class.simpleName)
                .param("reference", (event as? ShipmentEvent.ShipmentBooked)?.reference)
                .param("carrier", (event as? ShipmentEvent.ShipmentBooked)?.carrier)
                .param("reason", (event as? ShipmentEvent.ShipmentHeld)?.reason?.name)
                .param("at", Timestamp.from(event.at))
                .update()
        }
    }

    private fun eventOf(rs: ResultSet): ShipmentEvent {
        val at = rs.getTimestamp("at").toInstant()
        return when (val type = rs.getString("type")) {
            "ShipmentBooked" -> ShipmentEvent.ShipmentBooked(rs.getString("reference"), rs.getString("carrier"), at)
            "ShipmentDispatched" -> ShipmentEvent.ShipmentDispatched(at)
            "ShipmentHeld" -> ShipmentEvent.ShipmentHeld(HoldReason.valueOf(rs.getString("reason")), at)
            else -> error("Unknown shipment event type: $type")
        }
    }
}
