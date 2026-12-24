package com.example.reports

import kotlinx.coroutines.CompletableDeferred

class FakeReportApi : ReportApi {
    private val heldAnswer = CompletableDeferred<String>()

    override suspend fun exportReport(reportId: String): String = heldAnswer.await()

    fun releaseHeldExport(content: String) {
        heldAnswer.complete(content)
    }
}

class FakeFileStore : FileStore {
    private val files = mutableMapOf<String, String>()

    override fun save(name: String, content: String) {
        files[name] = content
    }

    fun savedFiles(): Map<String, String> = files.toMap()
}
