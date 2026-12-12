package dev.nymph.lyrics.model

import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows

/** Rhyme map, prefix match options and ranked sets (docs/features/rhyme_map.md). */
class RhymeMapDtoTest {
    private fun parse(text: String) = LyricsJson.parseToJsonElement(text)

    private fun <T> encoded(serializer: KSerializer<T>, value: T) = LyricsJson.encodeToJsonElement(serializer, value).jsonObject

    private fun <T> assertRoundTrip(serializer: KSerializer<T>, value: T) =
        assertEquals(value, LyricsJson.decodeFromString(serializer, LyricsJson.encodeToString(serializer, value)))

    // ---- match options ----

    @Test
    fun `match kinds and prefix modes use the server literals`() {
        assertEquals("\"rhyme\"", LyricsJson.encodeToString(MatchKind.serializer(), MatchKind.RHYME))
        assertEquals("\"prefix\"", LyricsJson.encodeToString(MatchKind.serializer(), MatchKind.PREFIX))
        assertEquals("\"sound\"", LyricsJson.encodeToString(PrefixMode.serializer(), PrefixMode.SOUND))
        assertEquals("\"spelling\"", LyricsJson.encodeToString(PrefixMode.serializer(), PrefixMode.SPELLING))
        assertNull(MatchKind.RHYME.requestValue)
        assertEquals(MatchKind.PREFIX, MatchKind.PREFIX.requestValue)
        assertNull(PrefixMode.SOUND.requestValue)
        assertEquals(PrefixMode.SPELLING, PrefixMode.SPELLING.requestValue)
        assertEquals(listOf(2, 3, 8), listOf(PrefixLimits.MIN_LETTERS, PrefixLimits.DEFAULT_LETTERS, PrefixLimits.MAX_LETTERS))
    }

    @Test
    fun `rhyme suggest and pattern suggest send match fields only when set`() {
        val rhyme = RhymeSuggestRequest(CanvasId("c1"), listOf(TextAnchorRef("con")))
        val plain = encoded(RhymeSuggestRequest.serializer(), rhyme)
        listOf("match", "prefix_mode", "min_prefix_letters").forEach { assertFalse(it in plain, it) }
        val prefix = rhyme.copy(match = MatchKind.PREFIX, prefixMode = PrefixMode.SPELLING, minPrefixLetters = 4)
        val body = encoded(RhymeSuggestRequest.serializer(), prefix)
        assertEquals(JsonPrimitive("prefix"), body["match"])
        assertEquals(JsonPrimitive("spelling"), body["prefix_mode"])
        assertEquals(JsonPrimitive(4), body["min_prefix_letters"])
        assertRoundTrip(RhymeSuggestRequest.serializer(), prefix)

        val pattern = PatternSuggestRequest(CanvasId("c1"), SnippetId("s1"), 0, 2, listOf(SlotSpec("s0", listOf(SpanRef(0, 0, 1)))))
        val patternPlain = encoded(PatternSuggestRequest.serializer(), pattern)
        listOf("match", "prefix_mode", "min_prefix_letters", "sets", "set_limit").forEach { assertFalse(it in patternPlain, it) }
        val withSets = pattern.copy(match = MatchKind.PREFIX, sets = false, setLimit = 50)
        val patternBody = encoded(PatternSuggestRequest.serializer(), withSets)
        assertEquals(JsonPrimitive("prefix"), patternBody["match"])
        assertEquals(JsonPrimitive(false), patternBody["sets"])
        assertEquals(JsonPrimitive(50), patternBody["set_limit"])
        assertRoundTrip(PatternSuggestRequest.serializer(), withSets)
    }

    @Test
    fun `bank rhymes request sends prefix fields only when they change the query`() {
        val rhyme = encoded(BankRhymesRequest.serializer(), BankRhymesRequest.of(BankRhymeAnchor.Text("con")))
        listOf("match", "prefix_mode", "min_prefix_letters").forEach { assertFalse(it in rhyme, it) }
        // prefix mode with a stray letter count: sound ignores it, so it is not sent
        val sound = encoded(BankRhymesRequest.serializer(), BankRhymesRequest.of(BankRhymeAnchor.Text("con"), match = MatchKind.PREFIX, minPrefixLetters = 5))
        assertEquals(JsonPrimitive("prefix"), sound["match"])
        assertFalse("prefix_mode" in sound)
        assertFalse("min_prefix_letters" in sound)
        val spelling = BankRhymesRequest.of(
            BankRhymeAnchor.Word(BankWordId("w1")), match = MatchKind.PREFIX, prefixMode = PrefixMode.SPELLING, minPrefixLetters = 5,
        )
        val body = encoded(BankRhymesRequest.serializer(), spelling)
        assertEquals(JsonPrimitive("spelling"), body["prefix_mode"])
        assertEquals(JsonPrimitive(5), body["min_prefix_letters"])
        assertEquals(JsonPrimitive("w1"), body["word_id"])
        // rhyme ignores the prefix mode entirely
        val ignored = encoded(BankRhymesRequest.serializer(), BankRhymesRequest.of(BankRhymeAnchor.Text("x"), prefixMode = PrefixMode.SPELLING))
        assertFalse("prefix_mode" in ignored)
    }

    @Test
    fun `responses default the match echo when the server omits it`() {
        val suggest = LyricsJson.decodeFromString(RhymeSuggestResponse.serializer(), """{"anchors":[],"candidates":[],"total":0,"elapsed_ms":1.0}""")
        assertEquals(MatchKind.RHYME, suggest.match)
        assertEquals(PrefixMode.SOUND, suggest.prefixMode)
        val prefix = LyricsJson.decodeFromString(
            RhymeSuggestResponse.serializer(),
            """{"anchors":[],"candidates":[],"total":0,"elapsed_ms":1.0,"match":"prefix","prefix_mode":"spelling"}""",
        )
        assertEquals(MatchKind.PREFIX, prefix.match)
        assertEquals(PrefixMode.SPELLING, prefix.prefixMode)

        val pattern = LyricsJson.decodeFromString(
            PatternSuggestResponse.serializer(),
            """{"slots":[],"line_matches":[],"line_match_total":0,"elapsed_ms":1.0,"order_applied":"rhyme"}""",
        )
        assertEquals(MatchKind.RHYME, pattern.match)
        assertTrue(pattern.sets.isEmpty())

        val bank = LyricsJson.decodeFromString(
            BankRhymesResponse.serializer(),
            """{"anchor":{"text":"con"},"matches":[],"order_applied":"rhyme","match":"prefix"}""",
        )
        assertEquals(MatchKind.PREFIX, bank.match)
        assertEquals(PrefixMode.SOUND, bank.prefixMode)
    }

    private val candidateJson = """{"id":"dict:confide","text":"confide","provenance":"dictionary","ephemeral":true,"syllable_count":2,
        "stress":"01","rhyme_key":["AY","D"],"syllables":[],"grid_line":{"cells":[],"syllable_count":0},"score":0.9,"match_depth":0,
        "best_anchor_id":"a","fits_slot":true,"alignment":[],"source":"dictionary","band":"strong","similarity":null"""

    @Test
    fun `candidates decode prefix_letters, null when absent`() {
        val withLetters = LyricsJson.decodeFromString(RhymeCandidate.serializer(), "$candidateJson,\"prefix_letters\":4}")
        assertEquals(4, withLetters.prefixLetters)
        assertNull(LyricsJson.decodeFromString(RhymeCandidate.serializer(), "$candidateJson}").prefixLetters)
        val pattern = LyricsJson.decodeFromString(PatternCandidate.serializer(), "$candidateJson,\"member_scores\":[0.9],\"prefix_letters\":3}")
        assertEquals(3, pattern.prefixLetters)
        val match = LyricsJson.decodeFromString(
            BankRhymeMatch.serializer(),
            """{"word":{"id":"w1","text":"confide","tags":[],"created_at":"2026-12-12T00:00:00Z"},"score":0.6,"match_depth":0,"prefix_letters":4}""",
        )
        assertEquals(4, match.prefixLetters)
    }

    // ---- ranked sets ----

    @Test
    fun `pattern sets decode and round trip`() {
        val body = """{"slots":[],"line_matches":[],"line_match_total":0,"elapsed_ms":1.0,"order_applied":"meaning",
            "sets":[{"picks":[{"slot_id":"s0","candidate":$candidateJson,"member_scores":[0.9]}}],
            "score":0.9,"weakest":0.9,"mean":0.9,"fits":1,"band":"strong","similarity":0.42}]}"""
        val response = LyricsJson.decodeFromString(PatternSuggestResponse.serializer(), body)
        val set = response.sets.single()
        assertEquals("s0", set.picks.single().slotId)
        assertEquals("confide", set.picks.single().candidate.text)
        assertEquals(RhymeBand.STRONG, set.band)
        assertEquals(1, set.fits)
        assertEquals(0.42, set.similarity)
        assertRoundTrip(PatternSuggestResponse.serializer(), response)
        assertEquals(20, PatternLimits.SET_LIMIT)
        assertEquals(50, PatternLimits.MAX_SET_LIMIT)
    }

    // ---- rhyme map ----

    @Test
    fun `map request encodes every field with the contract defaults`() {
        val request = RhymeMapRequest(CanvasId("c1"), SnippetId("s1"), 3, 4)
        assertEquals(
            parse(
                """{"canvas_id":"c1","snippet_id":"s1","line_start":3,"line_end":4,"match":"rhyme","prefix_mode":"sound",
                "min_prefix_letters":3,"min_score":0.75}""",
            ),
            parse(LyricsJson.encodeToString(RhymeMapRequest.serializer(), request)),
        )
        assertRoundTrip(RhymeMapRequest.serializer(), request.copy(match = MatchKind.PREFIX, prefixMode = PrefixMode.SPELLING, minPrefixLetters = 5))
    }

    private val mapJson = """{"lines":[{"line_index":0,"text":"cat in a hat","words":[{"word_index":0,"text":"cat","syllable_count":1,"stress":"1"}],
        "grid_line":{"cells":[],"syllable_count":4,"raw_text":"cat in a hat"}}],
        "groups":[{"id":"g0","colour":0,"label":"AE-T","cohesion":1.0,"band":"perfect","syllable_count":1,"lines_covered":1,
        "members":[{"line_index":0,"word_start":0,"word_end":1,"text":"cat","syllables":[{"cell_index":0,"word_index":0,"syllable_index":0}]},
        {"line_index":0,"word_start":3,"word_end":4,"text":"hat","syllables":[{"cell_index":3,"word_index":3,"syllable_index":0}],"prefix_letters":null,"extra":1}]}],
        "match":"rhyme","prefix_mode":"sound","elapsed_ms":3.2}"""

    @Test
    fun `map response decodes groups and members`() {
        val response = LyricsJson.decodeFromString(RhymeMapResponse.serializer(), mapJson)
        val group = response.groups.single()
        assertEquals("g0", group.id)
        assertEquals(MapBand.PERFECT, group.band)
        assertEquals(RhymeBand.PERFECT, group.band.rhymeBand)
        assertEquals(listOf("cat", "hat"), group.members.map { it.text })
        assertEquals(SpanRef(0, 3, 4), group.members[1].ref)
        assertEquals(MapSyllableRef(3, 3, 0), group.members[1].syllables.single())
        assertNull(group.members[1].prefixLetters)
        assertEquals(MatchKind.RHYME, response.match)
        assertRoundTrip(RhymeMapResponse.serializer(), response)
    }

    @Test
    fun `map bands exclude loose`() {
        assertThrows<SerializationException> { LyricsJson.decodeFromString(MapBand.serializer(), "\"loose\"") }
        assertEquals(MapBand.NEAR, LyricsJson.decodeFromString(MapBand.serializer(), "\"near\""))
    }

    @Test
    fun `map error code parses`() {
        assertEquals(RhymeMapErrorCode.RANGE_INVALID, RhymeMapErrorCode.parse("map_range_invalid"))
        assertNull(RhymeMapErrorCode.parse("pattern_range_invalid"))
        assertEquals(listOf(1, 16, 24), listOf(MapLimits.MIN_LINES, MapLimits.MAX_LINES, MapLimits.MAX_GROUPS))
        assertEquals(0.75, MapLimits.MIN_SCORE)
    }
}
