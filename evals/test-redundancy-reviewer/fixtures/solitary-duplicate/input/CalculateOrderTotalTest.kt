package com.example.orders.application

import com.example.orders.aLine
import com.example.orders.domain.Order
import org.assertj.core.api.Assertions.assertThat
import org.assertj.core.api.Assertions.assertThatThrownBy
import org.junit.jupiter.api.Test

private const val ORDER_ID = "order-1"
private const val MISSING_ORDER_ID = "order-404"

class CalculateOrderTotalTest {
    private val orders = FakeOrderRepository()
    private val calculateOrderTotal = CalculateOrderTotal(orders)

    @Test
    fun returns_zero_when_the_order_has_no_lines() {
        orders.save(Order(ORDER_ID, lines = emptyList()))

        val total = calculateOrderTotal.execute(ORDER_ID)

        assertThat(total).isEqualTo(0)
    }

    @Test
    fun returns_the_unit_price_times_the_quantity_for_a_single_line() {
        orders.save(Order(ORDER_ID, lines = listOf(aLine(unitPriceCents = 250, quantity = 3))))

        val total = calculateOrderTotal.execute(ORDER_ID)

        assertThat(total).isEqualTo(750)
    }

    @Test
    fun returns_the_sum_of_every_line() {
        orders.save(Order(ORDER_ID, lines = listOf(aLine(unitPriceCents = 250, quantity = 1), aLine(unitPriceCents = 100, quantity = 2))))

        val total = calculateOrderTotal.execute(ORDER_ID)

        assertThat(total).isEqualTo(450)
    }

    @Test
    fun fails_when_the_order_does_not_exist() {
        assertThatThrownBy { calculateOrderTotal.execute(MISSING_ORDER_ID) }
            .isInstanceOf(OrderNotFound::class.java)
    }
}
