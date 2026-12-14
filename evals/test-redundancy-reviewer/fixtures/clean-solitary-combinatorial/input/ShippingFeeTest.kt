package com.example.shipping.domain

import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.params.ParameterizedTest
import org.junit.jupiter.params.provider.CsvSource

class ShippingFeeTest {
    @ParameterizedTest(name = "{0} parcel of {1} g costs {2} cents")
    @CsvSource(
        "DOMESTIC, 1000, 490",
        "DOMESTIC, 1001, 790",
        "DOMESTIC, 5000, 790",
        "DOMESTIC, 5001, 1490",
        "EU, 500, 990",
        "EU, 8000, 2990",
        "WORLD, 500, 1790",
        "WORLD, 3000, 3290",
        "WORLD, 8000, 5990",
    )
    fun charges_the_rate_of_the_zone_and_weight_band(zone: Zone, weightGrams: Int, expectedCents: Long) {
        val fee = shippingFeeCents(zone, weightGrams)

        assertThat(fee).isEqualTo(expectedCents)
    }
}
