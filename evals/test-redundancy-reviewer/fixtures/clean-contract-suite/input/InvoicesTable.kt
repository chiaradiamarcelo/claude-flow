package com.example.invoices.adapters

import org.springframework.jdbc.core.simple.JdbcClient
import org.testcontainers.containers.PostgreSQLContainer
import org.postgresql.ds.PGSimpleDataSource
import java.sql.Timestamp
import java.time.Instant

object InvoicesTable {
    private val postgres = PostgreSQLContainer("postgres:17-alpine").apply { start() }

    val jdbc: JdbcClient = JdbcClient.create(
        PGSimpleDataSource().apply {
            setURL(postgres.jdbcUrl)
            user = postgres.username
            password = postgres.password
        },
    )

    fun empty() {
        jdbc.sql("CREATE TABLE IF NOT EXISTS invoices (id bigint PRIMARY KEY, issued_at timestamptz NOT NULL)").update()
        jdbc.sql("TRUNCATE invoices").update()
    }

    fun insert(id: Long, issuedAt: Instant) {
        jdbc.sql("INSERT INTO invoices (id, issued_at) VALUES (:id, :issuedAt)")
            .param("id", id)
            .param("issuedAt", Timestamp.from(issuedAt))
            .update()
    }

    fun storedIds(): List<Long> =
        jdbc.sql("SELECT id FROM invoices ORDER BY id").query(Long::class.java).list()
}
