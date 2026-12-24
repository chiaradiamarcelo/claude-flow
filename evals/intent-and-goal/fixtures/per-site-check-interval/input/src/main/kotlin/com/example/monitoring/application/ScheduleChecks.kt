package com.example.monitoring.application

import com.example.monitoring.domain.AccountId
import com.example.monitoring.domain.AccountRepository
import com.example.monitoring.domain.SiteRepository
import java.time.Instant

class ScheduleChecks(
    private val accounts: AccountRepository,
    private val sites: SiteRepository,
    private val queue: CheckQueue,
) {
    fun execute(accountId: AccountId, now: Instant) {
        val account = accounts.findById(accountId) ?: return
        for (site in sites.listForAccount(accountId)) {
            queue.enqueueDue(site.host, account.defaultCheckIntervalMinutes, now)
        }
    }
}
