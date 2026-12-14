package com.example.orders.infrastructure.config

import com.example.orders.application.port.OrderIds
import com.example.orders.application.port.OrderRepository
import com.example.orders.application.usecase.CreateOrder
import com.example.orders.infrastructure.ids.RandomOrderIds
import com.example.orders.infrastructure.repository.JdbcOrderRepository
import org.springframework.context.annotation.Bean
import org.springframework.context.annotation.Configuration
import org.springframework.jdbc.core.JdbcTemplate

@Configuration
class OrdersConfiguration {

    @Bean
    fun orderRepository(jdbc: JdbcTemplate): OrderRepository = JdbcOrderRepository(jdbc)

    @Bean
    fun orderIds(): OrderIds = RandomOrderIds()

    @Bean
    fun createOrder(orders: OrderRepository, ids: OrderIds) = CreateOrder(orders, ids)
}
