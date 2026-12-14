package com.example.render.domain

enum class RenderRegion { US, EU, SHARED }

data class AccountSettings(val renderRegion: RenderRegion? = null, val loadImages: Boolean? = null)

data class Account(val id: Long, val internal: Boolean, val settings: AccountSettings)
