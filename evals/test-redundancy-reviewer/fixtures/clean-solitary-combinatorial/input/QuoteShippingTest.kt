package com.example.shipping.application

import com.example.shipping.domain.Zone
import org.assertj.core.api.Assertions.assertThat
import org.assertj.core.api.Assertions.assertThatThrownBy
import org.junit.jupiter.api.Test

private const val ORDER_ID = "order-1"
private const val MISSING_ORDER_ID = "order-404"

class QuoteShippingTest {
    private val parcels = FakeParcelRepository()
    private val quoteShipping = QuoteShipping(parcels)

    @Test
    fun quotes_the_fee_for_the_destination_and_weight_of_the_orders_parcel() {
        parcels.save(Parcel(ORDER_ID, Zone.EU, weightGrams = 2_000))

        val fee = quoteShipping.execute(ORDER_ID)

        assertThat(fee).isEqualTo(1_690)
    }

    @Test
    fun fails_when_the_order_has_no_parcel() {
        assertThatThrownBy { quoteShipping.execute(MISSING_ORDER_ID) }
            .isInstanceOf(ParcelNotFound::class.java)
    }
}
