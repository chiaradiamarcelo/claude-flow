package com.example.render.application

import com.example.render.domain.Account
import com.example.render.domain.RenderRegion
import org.springframework.beans.factory.annotation.Value
import org.springframework.stereotype.Component

@Component
class RenderRegions(
    @Value("\${DEFAULT_RENDER_REGION:SHARED}") private val defaultRegion: RenderRegion,
    @Value("\${RENDER_TIMEOUT_MS:20000}") private val renderTimeoutMs: Long,
) {
    fun regionFor(account: Account): RenderRegion = account.settings.renderRegion ?: defaultRegion

    fun timeoutFor(account: Account): Long {
        if (account.id == 48213L) {
            return 60_000
        }
        return renderTimeoutMs
    }
}

class UnknownRenderRegion(region: String) :
    RuntimeException("Unknown render region \"$region\". Please contact support@acme.io")
