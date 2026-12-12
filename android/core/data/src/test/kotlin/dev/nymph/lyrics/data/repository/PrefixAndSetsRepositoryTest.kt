package dev.nymph.lyrics.data.repository

import dev.nymph.lyrics.data.MockServerTest
import dev.nymph.lyrics.model.BankRhymeAnchor
import dev.nymph.lyrics.model.BankRhymesRequest
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PatternSuggestRequest
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeBand
import dev.nymph.lyrics.model.RhymeSuggestRequest
import dev.nymph.lyrics.model.SlotSpec
import dev.nymph.lyrics.model.SnippetId
import dev.nymph.lyrics.model.SpanRef
import dev.nymph.lyrics.model.TextAnchorRef
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

/** Prefix match fields and ranked sets over the three repositories (docs/features/rhyme_map.md). */
class PrefixAndSetsRepositoryTest : MockServerTest() {
    private val nlp by lazy { HttpNlpRepository(api) }
    private val patterns by lazy { HttpRhymePatternRepository(api) }
    private val bank by lazy { HttpWordBankRepository(api) }

    private val gridLine = """{"cells":[{"syllable":"con","stress":1,"word_index":0}],"syllable_count":1,"raw_text":"con"}"""

    private fun candidate(id: String, text: String, letters: Int?): String =
        """{"id":"$id","text":"$text","provenance":"dictionary","ephemeral":true,"syllable_count":3,"stress":"100",
        "rhyme_key":["AA","N"],"syllables":[],"grid_line":$gridLine,"tags":[],"score":0.75,"match_depth":0,
        "best_anchor_id":"text:0","fits_slot":false,"alignment":[],"source":"dictionary","band":"near"""" +
            (if (letters != null) ""","prefix_letters":$letters""" else "") + "}"

    private fun patternCandidate(id: String, text: String): String =
        candidate(id, text, null).dropLast(1) + ""","member_scores":[0.9,0.8]}"""

    private val span = """{"line_index":0,"word_start":0,"word_end":1,"text":"steady","syllable_count":2,"stress":"10","rhyme_key":["EH"],"syllables":[]}"""
    private val slot = """{"id":"s0","members":[$span],"coverage":1,"full":false,"default_on":true,"k":2,"cohesion":1.0,"syllable_count":2,"stress":"10"}"""

    @Test
    fun `rhyme-suggest sends spelling prefix and reads prefix letters and the echo`() = runTest {
        enqueue(200, """{"anchors":[],"candidates":[${candidate("dict:confident", "confident", 4)}],"total":1,"elapsed_ms":2.0,
            "match":"prefix","prefix_mode":"spelling"}""")
        val request = RhymeSuggestRequest(CanvasId("c1"), listOf(TextAnchorRef("confidence")), match = MatchKind.PREFIX, prefixMode = PrefixMode.SPELLING)
        val response = (nlp.rhymeSuggest(request) as ApiResult.Success).value
        assertEquals(4, response.candidates.single().prefixLetters)
        assertEquals(MatchKind.PREFIX, response.match)
        assertEquals(PrefixMode.SPELLING, response.prefixMode)
        assertRequest(
            take(),
            "POST",
            "/api/nlp/rhyme-suggest",
            """{"canvas_id":"c1","anchors":[{"kind":"text","text":"confidence"}],"context":[],"k":2,"min_score":0.5,
               "sources":["notes","dictionary"],"include_rare":false,"exclude_ids":[],"limit":40,"offset":0,
               "match":"prefix","prefix_mode":"spelling"}""",
        )
    }

    @Test
    fun `a rhyme answer without echoes reads as rhyme by sound`() = runTest {
        enqueue(200, """{"anchors":[],"candidates":[${candidate("dict:tin", "tin", null)}],"total":1,"elapsed_ms":2.0}""")
        val response = (nlp.rhymeSuggest(RhymeSuggestRequest(CanvasId("c1"), listOf(TextAnchorRef("in")))) as ApiResult.Success).value
        assertEquals(MatchKind.RHYME, response.match)
        assertEquals(PrefixMode.SOUND, response.prefixMode)
        assertNull(response.candidates.single().prefixLetters)
        take()
    }

    @Test
    fun `pattern suggest sends sound prefix and page-level sets off, and reads ranked sets`() = runTest {
        enqueue(200, """{"slots":[{"slot":$slot,"candidates":[${patternCandidate("dict:ready", "ready")}],"total":1}],
            "line_matches":[],"line_match_total":0,"elapsed_ms":5.0,"match":"prefix",
            "sets":[{"picks":[{"slot_id":"s0","candidate":${patternCandidate("dict:ready", "ready")}}],
                     "score":0.8123,"weakest":0.75,"mean":0.75,"fits":0,"band":"near","similarity":null}]}""")
        val request = PatternSuggestRequest(
            CanvasId("c1"), SnippetId("s1"), 0, 2, listOf(SlotSpec("s0", listOf(SpanRef(0, 0, 1)))),
            lineMatches = false, match = MatchKind.PREFIX, sets = false,
        )
        val response = (patterns.suggest(request) as ApiResult.Success).value
        val set = response.sets.single()
        assertEquals(listOf("s0"), set.picks.map { it.slotId })
        assertEquals("ready", set.picks.single().candidate.text)
        assertEquals(RhymeBand.NEAR, set.band)
        assertEquals(0.8123, set.score)
        assertEquals(MatchKind.PREFIX, response.match)
        assertEquals(PrefixMode.SOUND, response.prefixMode)
        assertRequest(
            take(),
            "POST",
            "/api/nlp/rhyme-pattern/suggest",
            """{"canvas_id":"c1","snippet_id":"s1","line_start":0,"line_end":2,
               "slots":[{"id":"s0","members":[{"line_index":0,"word_start":0,"word_end":1}]}],
               "min_score":0.5,"sources":["notes","dictionary"],"include_rare":false,"exclude_ids":[],"limit":30,
               "offsets":{},"line_matches":false,"line_match_limit":30,"line_match_offset":0,"match":"prefix","sets":false}""",
        )
    }

    @Test
    fun `pattern answers without sets read as no sets`() = runTest {
        enqueue(200, """{"slots":[],"line_matches":[],"line_match_total":0,"elapsed_ms":1.0}""")
        val request = PatternSuggestRequest(CanvasId("c1"), SnippetId("s1"), 0, 2, listOf(SlotSpec("s0", listOf(SpanRef(0, 0, 1)))))
        assertEquals(emptyList<Any>(), (patterns.suggest(request) as ApiResult.Success).value.sets)
        take()
    }

    @Test
    fun `word bank rhymes sends prefix by spelling and reads prefix letters`() = runTest {
        val word = """{"id":"w1","text":"confident","tags":[],"created_at":"2026-11-04T10:00:00Z"}"""
        enqueue(200, """{"anchor":{"text":"confidence","rhyme_key":["AH","N","S"],"syllable_count":3},
            "matches":[{"word":$word,"score":0.8,"match_depth":0,"band":"near","prefix_letters":7}],"match":"prefix","prefix_mode":"spelling"}""")
        val request = BankRhymesRequest.of(BankRhymeAnchor.Text("confidence"), match = MatchKind.PREFIX, prefixMode = PrefixMode.SPELLING)
        val response = (bank.rhymes(request) as ApiResult.Success).value
        assertEquals(7, response.matches.single().prefixLetters)
        assertEquals(PrefixMode.SPELLING, response.prefixMode)
        assertRequest(
            take(),
            "POST",
            "/api/word-bank/rhymes",
            """{"text":"confidence","min_score":0.5,"k":2,"limit":100,"match":"prefix","prefix_mode":"spelling"}""",
        )
    }
}
