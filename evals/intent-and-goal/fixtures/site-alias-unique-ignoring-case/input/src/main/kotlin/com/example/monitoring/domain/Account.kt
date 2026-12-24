package com.example.monitoring.domain

@JvmInline
value class AccountId(val value: String)

enum class Plan { BASIC, GROWTH, ENTERPRISE }

data class Account(
    val id: AccountId,
    val plan: Plan,
    val defaultCheckIntervalMinutes: Int,
)
