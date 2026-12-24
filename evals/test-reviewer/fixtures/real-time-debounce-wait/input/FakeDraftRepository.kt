package com.example.drafts

class FakeDraftRepository : DraftRepository {
    private val drafts = mutableListOf<String>()

    override fun save(text: String) {
        drafts += text
    }

    fun savedDrafts(): List<String> = drafts.toList()
}
