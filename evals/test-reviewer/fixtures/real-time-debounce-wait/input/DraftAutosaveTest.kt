package com.example.drafts

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancel
import org.assertj.core.api.Assertions.assertThat
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import kotlin.time.Duration.Companion.milliseconds

class DraftAutosaveTest {

    private lateinit var drafts: FakeDraftRepository
    private lateinit var scope: CoroutineScope
    private lateinit var autosave: DraftAutosave

    @BeforeEach
    fun setUp() {
        drafts = FakeDraftRepository()
        scope = CoroutineScope(Dispatchers.Default)
        autosave = DraftAutosave(scope, drafts, AUTOSAVE_DELAY)
    }

    @AfterEach
    fun tearDown() {
        scope.cancel()
    }

    @Test
    fun saves_the_draft_once_the_autosave_delay_has_passed() {
        autosave.edit(FIRST_TEXT)

        Thread.sleep(AUTOSAVE_DELAY.inWholeMilliseconds * 2)

        assertThat(drafts.savedDrafts()).containsExactly(FIRST_TEXT)
    }

    @Test
    fun saves_nothing_before_the_autosave_delay_has_passed() {
        autosave.edit(FIRST_TEXT)

        Thread.sleep(AUTOSAVE_DELAY.inWholeMilliseconds / 2)

        assertThat(drafts.savedDrafts()).isEmpty()
    }

    @Test
    fun restarts_the_autosave_delay_when_the_draft_is_edited_again() {
        autosave.edit(FIRST_TEXT)
        Thread.sleep(AUTOSAVE_DELAY.inWholeMilliseconds / 2)
        autosave.edit(LATEST_TEXT)

        Thread.sleep(AUTOSAVE_DELAY.inWholeMilliseconds / 2)

        assertThat(drafts.savedDrafts()).isEmpty()
    }

    @Test
    fun saves_only_the_latest_text_when_the_draft_is_edited_again_within_the_delay() {
        autosave.edit(FIRST_TEXT)
        autosave.edit(LATEST_TEXT)

        Thread.sleep(AUTOSAVE_DELAY.inWholeMilliseconds * 2)

        assertThat(drafts.savedDrafts()).containsExactly(LATEST_TEXT)
    }

    companion object {
        private val AUTOSAVE_DELAY = 100.milliseconds
        private const val FIRST_TEXT = "Hello"
        private const val LATEST_TEXT = "Hello world"
    }
}
