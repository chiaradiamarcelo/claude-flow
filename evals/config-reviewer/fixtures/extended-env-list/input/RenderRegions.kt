package com.example.render.application

import com.example.render.domain.Account
import com.example.render.domain.RenderRegion
import org.springframework.beans.factory.annotation.Value
import org.springframework.stereotype.Component

@Component
class RenderRegions(
    @Value("\${DEFAULT_RENDER_REGION:SHARED}") private val defaultRegion: RenderRegion,
    @Value("\${US_ONLY_RENDERING_FOR_USERS:}") private val usOnlyAccounts: List<Long>,
) {
    fun regionFor(account: Account): RenderRegion {
        if (account.id in usOnlyAccounts) {
            return RenderRegion.US
        }
        return account.settings.renderRegion ?: defaultRegion
    }
}

class UnknownRenderRegion(region: String) :
    RuntimeException("Unknown render region \"$region\". Please contact support@acme.io")
