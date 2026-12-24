package com.example.monitoring.domain

interface SiteRepository {
    fun findByHost(host: String): Site?
    fun listForAccount(accountId: AccountId): List<Site>
    fun save(site: Site)
}
