class OrdersControllerIT {

    private lateinit var orders: FakeOrderRepository
    private lateinit var client: TestHttpClient

    @BeforeEach
    fun setUp() {
        orders = FakeOrderRepository()
        client = TestHttpClient(OrdersController(ListOrders(orders)))
    }

    @Test
    fun returns_200_with_the_orders() {
        orders.save(anOrder(id = "id_1", amount = 99.99))

        val response = client.get("/orders")

        assertThat(response.body).isEqualTo(listOf(mapOf("id" to "id_1", "amount" to 99.99)))
        assertThat(response.status).isEqualTo(200)
    }
}
