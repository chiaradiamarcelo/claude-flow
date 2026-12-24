package com.example.reports

import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test

class ReportDownloadTest {

    private lateinit var api: FakeReportApi
    private lateinit var files: FakeFileStore
    private lateinit var testScope: TestScope
    private lateinit var download: ReportDownload

    @BeforeEach
    fun setUp() {
        api = FakeReportApi()
        files = FakeFileStore()
        testScope = TestScope()
        download = ReportDownload(testScope.backgroundScope, api, files)
    }

    @Test
    fun saves_the_report_under_its_id_when_the_export_arrives() = testScope.runTest {
        download.start(REPORT_ID)

        api.releaseHeldExport(REPORT_CONTENT)
        runCurrent()

        assertThat(files.savedFiles()).isEqualTo(mapOf("$REPORT_ID.csv" to REPORT_CONTENT))
    }

    @Test
    fun saves_no_file_when_the_download_is_cancelled_before_the_export_arrives() = testScope.runTest {
        download.start(REPORT_ID)
        runCurrent()
        download.cancel()

        api.releaseHeldExport(REPORT_CONTENT)
        runCurrent()

        assertThat(files.savedFiles()).isEmpty()
    }

    companion object {
        private const val REPORT_ID = "report-1"
        private const val REPORT_CONTENT = "url,status"
    }
}
