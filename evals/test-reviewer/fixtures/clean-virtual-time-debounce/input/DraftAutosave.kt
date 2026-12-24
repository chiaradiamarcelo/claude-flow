package com.example.drafts

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.time.Duration

interface DraftRepository {
    fun save(text: String)
}

class DraftAutosave(
    private val scope: CoroutineScope,
    private val drafts: DraftRepository,
    private val autosaveDelay: Duration,
) {
    private var pendingSave: Job? = null

    fun edit(text: String) {
        pendingSave?.cancel()
        pendingSave = scope.launch {
            delay(autosaveDelay)
            drafts.save(text)
        }
    }
}
