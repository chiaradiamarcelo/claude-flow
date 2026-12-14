package com.example.orders.domain

import com.example.orders.aLine
import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.Test

class TotalOfLinesTest {
    @Test
    fun returns_zero_when_there_are_no_lines() {
        val total = totalOfLines(emptyList())

        assertThat(total).isEqualTo(0)
    }

    @Test
    fun returns_the_unit_price_times_the_quantity_for_a_single_line() {
        val total = totalOfLines(listOf(aLine(unitPriceCents = 250, quantity = 3)))

        assertThat(total).isEqualTo(750)
    }

    @Test
    fun returns_the_sum_of_every_line() {
        val total = totalOfLines(listOf(aLine(unitPriceCents = 250, quantity = 1), aLine(unitPriceCents = 100, quantity = 2)))

        assertThat(total).isEqualTo(450)
    }
}
