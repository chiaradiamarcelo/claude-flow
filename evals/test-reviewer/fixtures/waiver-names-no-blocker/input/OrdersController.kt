package com.example.orders.api

import com.example.orders.application.usecase.CreateOrder
import jakarta.validation.Valid
import jakarta.validation.constraints.Min
import jakarta.validation.constraints.NotBlank
import jakarta.validation.constraints.NotNull
import org.springframework.http.ResponseEntity
import org.springframework.web.bind.annotation.PostMapping
import org.springframework.web.bind.annotation.RequestBody
import org.springframework.web.bind.annotation.RequestMapping
import org.springframework.web.bind.annotation.RestController
import java.net.URI

data class CreateOrderRequest(
    @field:NotNull @field:Min(1) val amountCents: Long?,
    @field:NotBlank val currencyCode: String?,
)

@RestController
@RequestMapping("/orders")
class OrdersController(private val createOrder: CreateOrder) {

    @PostMapping
    fun create(@Valid @RequestBody request: CreateOrderRequest): ResponseEntity<Unit> {
        val orderId = createOrder.execute(request.amountCents!!, request.currencyCode!!)
        return ResponseEntity.created(URI.create("/orders/$orderId")).build()
    }
}
