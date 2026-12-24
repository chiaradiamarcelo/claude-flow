package com.example.monitoring.domain

data class Site(
    val host: String,
    val accountId: AccountId,
    val verified: Boolean,
) {
    fun belongsTo(accountId: AccountId): Boolean = this.accountId == accountId
}
