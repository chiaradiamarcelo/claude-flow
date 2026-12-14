package com.example.shipping.domain

enum class Zone { DOMESTIC, EU, WORLD }

private enum class WeightBand { LIGHT, MEDIUM, HEAVY }

private const val LIGHT_LIMIT_GRAMS = 1_000
private const val MEDIUM_LIMIT_GRAMS = 5_000

private val FEE_CENTS = mapOf(
    Zone.DOMESTIC to mapOf(WeightBand.LIGHT to 490L, WeightBand.MEDIUM to 790L, WeightBand.HEAVY to 1_490L),
    Zone.EU to mapOf(WeightBand.LIGHT to 990L, WeightBand.MEDIUM to 1_690L, WeightBand.HEAVY to 2_990L),
    Zone.WORLD to mapOf(WeightBand.LIGHT to 1_790L, WeightBand.MEDIUM to 3_290L, WeightBand.HEAVY to 5_990L),
)

private fun weightBand(weightGrams: Int): WeightBand = when {
    weightGrams <= LIGHT_LIMIT_GRAMS -> WeightBand.LIGHT
    weightGrams <= MEDIUM_LIMIT_GRAMS -> WeightBand.MEDIUM
    else -> WeightBand.HEAVY
}

fun shippingFeeCents(zone: Zone, weightGrams: Int): Long =
    FEE_CENTS.getValue(zone).getValue(weightBand(weightGrams))
