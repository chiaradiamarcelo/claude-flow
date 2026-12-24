package com.example.monitoring.domain

interface AccountRepository {
    fun findById(id: AccountId): Account?
}
