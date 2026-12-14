class CreateOrderControllerIT {

    private lateinit var orders: FakeOrderRepository
    private lateinit var client: TestHttpClient

    @BeforeEach
    fun setUp() {
        orders = FakeOrderRepository()
        client = TestHttpClient(OrderController(CreateOrder(orders, FixedOrderIds("id_1"))))
    }

    @Test
    fun returns_201_when_the_order_is_created() {
        val response = client.post("/orders", body = mapOf("amount" to 99.99, "currency" to "USD"))

        assertThat(response.status).isEqualTo(201)
        assertThat(response.header("Location")).isEqualTo("/orders/id_1")
    }
}
