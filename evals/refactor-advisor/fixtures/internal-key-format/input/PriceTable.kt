package com.example.quotes.domain

enum class Region { EU, US }

enum class Tier { STANDARD, PRIORITY }

private val BASE_CENTS = mapOf(Region.EU to 900L, Region.US to 1_000L)
private val TIER_MULTIPLIER = mapOf(Tier.STANDARD to 1L, Tier.PRIORITY to 2L)

fun renderPriceTable(): Map<String, Long> =
    Region.entries.flatMap { region ->
        Tier.entries.map { tier ->
            "${region.name.lowercase()}:${tier.name.lowercase()}" to BASE_CENTS.getValue(region) * TIER_MULTIPLIER.getValue(tier)
        }
    }.toMap()
