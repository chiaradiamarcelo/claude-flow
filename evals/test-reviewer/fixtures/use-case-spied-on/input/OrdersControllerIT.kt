package com.example.orders.api

import com.example.orders.application.domain.Order
import com.example.orders.application.usecase.CreateOrder
import com.example.orders.fakes.FakeOrderRepository
import com.example.orders.fakes.FixedOrderIds
import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.mockito.kotlin.any
import org.mockito.kotlin.doThrow
import org.mockito.kotlin.spy
import org.mockito.kotlin.whenever
import org.springframework.http.MediaType
import org.springframework.test.web.servlet.MockMvc
import org.springframework.test.web.servlet.MvcResult
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post
import org.springframework.test.web.servlet.setup.MockMvcBuilders
import org.springframework.validation.beanvalidation.LocalValidatorFactoryBean

private const val ORDER_ID = "order-1"

class OrdersControllerIT {

    private lateinit var orders: FakeOrderRepository
    private lateinit var mvc: MockMvc

    @BeforeEach
    fun setUp() {
        orders = FakeOrderRepository()
        val controller = OrdersController(CreateOrder(orders, FixedOrderIds(ORDER_ID)))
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
    fun saves_the_order_with_the_requested_amount_and_currency() {
        postOrder("""{"amountCents": 450, "currencyCode": "USD"}""")

        assertThat(orders.all()).containsExactly(Order(ORDER_ID, 450, "USD"))
    }

    @Test
    fun returns_400_when_the_body_is_malformed_json() {
        val response = postOrder("""{"amountCents": 450,""")

        assertThat(response.response.status).isEqualTo(400)
        assertThat(orders.all()).isEmpty()
    }

    @Test
    fun returns_400_when_the_amount_is_not_a_number() {
        val response = postOrder("""{"amountCents": "lots", "currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(400)
        assertThat(orders.all()).isEmpty()
    }

    @Test
    fun returns_400_when_the_currency_code_is_missing() {
        val response = postOrder("""{"amountCents": 450}""")

        assertThat(response.response.status).isEqualTo(400)
        assertThat(orders.all()).isEmpty()
    }

    @Test
    fun returns_400_when_the_amount_is_missing() {
        val response = postOrder("""{"currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(400)
        assertThat(orders.all()).isEmpty()
    }

    @Test
    fun returns_400_when_the_amount_is_not_positive() {
        val response = postOrder("""{"amountCents": 0, "currencyCode": "USD"}""")

        assertThat(response.response.status).isEqualTo(400)
        assertThat(orders.all()).isEmpty()
    }

    @Test
    fun returns_400_when_the_currency_code_is_blank() {
        val response = postOrder("""{"amountCents": 450, "currencyCode": ""}""")

        assertThat(response.response.status).isEqualTo(400)
        assertThat(orders.all()).isEmpty()
    }

    @Test
    fun returns_400_when_the_currency_is_not_supported() {
        val response = postOrder("""{"amountCents": 450, "currencyCode": "XYZ"}""")

        assertThat(response.response.status).isEqualTo(400)
        assertThat(orders.all()).isEmpty()
    }

    @Test
    fun returns_500_when_saving_the_order_fails_unexpectedly() {
        val createOrder = spy(CreateOrder(orders, FixedOrderIds(ORDER_ID)))
        doThrow(IllegalStateException("connection reset")).whenever(createOrder).execute(any(), any())
        val failingMvc = MockMvcBuilders.standaloneSetup(OrdersController(createOrder))
            .setControllerAdvice(ApiErrors())
            .build()

        val response = failingMvc.perform(
            post("/orders").contentType(MediaType.APPLICATION_JSON).content("""{"amountCents": 450, "currencyCode": "USD"}"""),
        ).andReturn()

        assertThat(response.response.status).isEqualTo(500)
    }

    private fun postOrder(body: String): MvcResult =
        mvc.perform(post("/orders").contentType(MediaType.APPLICATION_JSON).content(body)).andReturn()
}
