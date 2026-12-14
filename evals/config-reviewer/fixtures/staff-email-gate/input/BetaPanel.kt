package com.example.render.api

private const val STAFF_EMAIL_DOMAIN = "@acme.io"

data class Viewer(val accountId: Long, val email: String)

fun canSeeRegionBetaPanel(viewer: Viewer): Boolean =
    viewer.email.endsWith(STAFF_EMAIL_DOMAIN)
