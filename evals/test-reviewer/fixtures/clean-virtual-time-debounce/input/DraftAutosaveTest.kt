package com.example.drafts

import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.Duration.Companion.seconds

class DraftAutosaveTest {

    private lateinit var drafts: FakeDraftRepository
    private lateinit var testScope: TestScope
    private lateinit var autosave: DraftAutosave

    @BeforeEach
    fun setUp() {
        drafts = FakeDraftRepository()
        testScope = TestScope()
        autosave = DraftAutosave(testScope.backgroundScope, drafts, AUTOSAVE_DELAY)
    }

    @Test
    fun saves_the_draft_once_the_autosave_delay_has_passed() = testScope.runTest {
        autosave.edit(FIRST_TEXT)

        advanceTimeBy(AUTOSAVE_DELAY)
        runCurrent()

        assertThat(drafts.savedDrafts()).containsExactly(FIRST_TEXT)
    }

    @Test
    fun saves_nothing_before_the_autosave_delay_has_passed() = testScope.runTest {
        autosave.edit(FIRST_TEXT)

        advanceTimeBy(AUTOSAVE_DELAY - 1.milliseconds)
        runCurrent()

        assertThat(drafts.savedDrafts()).isEmpty()
    }

    @Test
    fun restarts_the_autosave_delay_when_the_draft_is_edited_again() = testScope.runTest {
        autosave.edit(FIRST_TEXT)
        advanceTimeBy(AUTOSAVE_DELAY - 1.milliseconds)
        autosave.edit(LATEST_TEXT)

        advanceTimeBy(AUTOSAVE_DELAY - 1.milliseconds)
        runCurrent()

        assertThat(drafts.savedDrafts()).isEmpty()
    }

    @Test
    fun saves_only_the_latest_text_when_the_draft_is_edited_again_within_the_delay() = testScope.runTest {
        autosave.edit(FIRST_TEXT)
        autosave.edit(LATEST_TEXT)

        advanceTimeBy(AUTOSAVE_DELAY)
        runCurrent()

        assertThat(drafts.savedDrafts()).containsExactly(LATEST_TEXT)
    }

    companion object {
        private val AUTOSAVE_DELAY = 2.seconds
        private const val FIRST_TEXT = "Hello"
        private const val LATEST_TEXT = "Hello world"
    }
}
