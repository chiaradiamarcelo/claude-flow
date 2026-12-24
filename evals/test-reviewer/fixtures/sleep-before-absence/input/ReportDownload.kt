package com.example.reports

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

interface ReportApi {
    suspend fun exportReport(reportId: String): String
}

interface FileStore {
    fun save(name: String, content: String)
}

class ReportDownload(
    private val scope: CoroutineScope,
    private val api: ReportApi,
    private val files: FileStore,
) {
    @Volatile
    private var cancelled = false

    fun start(reportId: String) {
        scope.launch {
            val content = api.exportReport(reportId)
            if (!cancelled) files.save("$reportId.csv", content)
        }
    }

    fun cancel() {
        cancelled = true
    }
}
