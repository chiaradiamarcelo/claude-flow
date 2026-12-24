package com.example.monitoring.application

import java.time.Instant

interface CheckQueue {
    fun enqueueDue(host: String, intervalMinutes: Int, now: Instant)
}
