package com.example.orders.api

import com.example.orders.application.usecase.CreateOrder
import com.example.orders.application.usecase.UnsupportedCurrency
import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.mockito.kotlin.any
import org.mockito.kotlin.doReturn
import org.mockito.kotlin.mock
import org.mockito.kotlin.verify
import org.mockito.kotlin.verifyNoInteractions
import org.mockito.kotlin.whenever
import org.springframework.http.MediaType
import org.springframework.test.web.servlet.MockMvc
import org.springframework.test.web.servlet.MvcResult
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post
import org.springframework.test.web.servlet.setup.MockMvcBuilders
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean

private const val ORDER_ID = "order-1"

class OrdersControllerIT {

    private lateinit var createOrder: CreateOrder
    private lateinit var mvc: MockMvc

    @BeforeEach
    fun setUp() {
        createOrder = mock { on { execute(any(), any()) } doReturn ORDER_ID }
        val controller = OrdersController(createOrder)
        mvc = MockMvcBuilders.standaloneSetup(controller)
            .setControllerAdvice(ApiErrors())
            .setValidator(LocalValidatorFactoryBean().apply { afterPropertiesSet() })
            .build()
    }

    @Test
    fun returns_201_with_the_location_of_the_created_order() {
        val response = postOrder("""{"amountCents": 450, "currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(201)
        assertThat(response.response.getHeader("Location")).isEqualTo("/orders/$ORDER_ID")
    }

    @Test
    fun creates_the_order_with_the_requested_amount_and_currency() {
        postOrder("""{"amountCents": 450, "currencyCode": "USD"}""")

        verify(createOrder).execute(450, "USD")
    }

    @Test
    fun returns_400_when_the_body_is_malformed_json() {
        val response = postOrder("""{"amountCents": 450,""")

        assertThat(response.response.status).isEqualTo(400)
        verifyNoInteractions(createOrder)
    }

    @Test
    fun returns_400_when_the_amount_is_not_a_number() {
        val response = postOrder("""{"amountCents": "lots", "currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(400)
        verifyNoInteractions(createOrder)
    }

    @Test
    fun returns_400_when_the_currency_code_is_missing() {
        val response = postOrder("""{"amountCents": 450}""")

        assertThat(response.response.status).isEqualTo(400)
        verifyNoInteractions(createOrder)
    }

    @Test
    fun returns_400_when_the_amount_is_missing() {
        val response = postOrder("""{"currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(400)
        verifyNoInteractions(createOrder)
    }

    @Test
    fun returns_400_when_the_amount_is_not_positive() {
        val response = postOrder("""{"amountCents": 0, "currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(400)
        verifyNoInteractions(createOrder)
    }

    @Test
    fun returns_400_when_the_currency_code_is_blank() {
        val response = postOrder("""{"amountCents": 450, "currencyCode": ""}""")

        assertThat(response.response.status).isEqualTo(400)
        verifyNoInteractions(createOrder)
    }

    @Test
    fun returns_400_when_the_currency_is_not_supported() {
        whenever(createOrder.execute(450, "XYZ")).thenThrow(UnsupportedCurrency("XYZ"))

        val response = postOrder("""{"amountCents": 450, "currencyCode": "XYZ"}""")

        assertThat(response.response.status).isEqualTo(400)
    }

    @Test
    fun returns_500_when_saving_the_order_fails_unexpectedly() {
        whenever(createOrder.execute(450, "USD")).thenThrow(IllegalStateException("connection reset"))

        val response = postOrder("""{"amountCents": 450, "currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(500)
    }

    private fun postOrder(body: String): MvcResult =
        mvc.perform(post("/orders").contentType(MediaType.APPLICATION_JSON).content(body)).andReturn()
}
