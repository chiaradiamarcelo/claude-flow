package com.example.reports

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancel
import org.assertj.core.api.Assertions.assertThat
import org.awaitility.Awaitility.await
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test

class ReportDownloadTest {

    private lateinit var api: FakeReportApi
    private lateinit var files: FakeFileStore
    private lateinit var scope: CoroutineScope
    private lateinit var download: ReportDownload

    @BeforeEach
    fun setUp() {
        api = FakeReportApi()
        files = FakeFileStore()
        scope = CoroutineScope(Dispatchers.Default)
        download = ReportDownload(scope, api, files)
    }

    @AfterEach
    fun tearDown() {
        scope.cancel()
    }

    @Test
    fun saves_the_report_under_its_id_when_the_export_arrives() {
        download.start(REPORT_ID)

        api.releaseHeldExport(REPORT_CONTENT)

        await().untilAsserted {
            assertThat(files.savedFiles()).isEqualTo(mapOf("$REPORT_ID.csv" to REPORT_CONTENT))
        }
    }

    @Test
    fun saves_no_file_when_the_download_is_cancelled_before_the_export_arrives() {
        download.start(REPORT_ID)
        download.cancel()

        api.releaseHeldExport(REPORT_CONTENT)
        Thread.sleep(50)

        assertThat(files.savedFiles()).isEmpty()
    }

    companion object {
        private const val REPORT_ID = "report-1"
        private const val REPORT_CONTENT = "url,status"
    }
}
