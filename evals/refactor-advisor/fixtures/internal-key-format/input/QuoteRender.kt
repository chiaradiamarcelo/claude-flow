package com.example.quotes.domain

data class RenderQuote(val region: Region, val tier: Tier, val renders: Int, val totalCents: Long)

class QuoteRender {
    private val prices = renderPriceTable()

    fun quote(region: Region, tier: Tier, renders: Int): RenderQuote {
        val unitCents = prices["${region.name.lowercase()}:${tier.name.lowercase()}"] ?: 0L

        return RenderQuote(region, tier, renders, totalCents = unitCents * renders)
    }
}
