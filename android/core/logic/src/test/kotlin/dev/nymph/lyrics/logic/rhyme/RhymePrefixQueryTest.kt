package dev.nymph.lyrics.logic.rhyme

import dev.nymph.lyrics.logic.snippet
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeK
import dev.nymph.lyrics.model.RhymeSuggestRequest
import dev.nymph.lyrics.model.SnippetId
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

/** The Rhyme | Prefix switch on single-anchor suggestions. */
class RhymePrefixQueryTest {
    private val a = snippet("a", rawText = "orange door hinge")
    private val selection = RhymeSelection(setOf(SnippetId("a")), mapOf(SnippetId("a") to a))
    private val typedOnly = RhymeSelection(emptySet(), emptyMap(), typedText = "confidence")

    private fun query(params: RhymeQueryParams, sel: RhymeSelection = selection, offset: Int = 0): RhymeSuggestRequest =
        (planRhymeQuery(CanvasId("c1"), params, sel, offset) as RhymeQueryPlan.Query).request

    @Test
    fun `rhyme sends none of the match fields`() {
        val r = query(RhymeQueryParams())
        assertNull(r.match)
        assertNull(r.prefixMode)
        assertNull(r.minPrefixLetters)
    }

    @Test
    fun `sound prefix sends only match, on every page, with the chosen k`() {
        val params = RhymeQueryParams(k = RhymeK.K3, match = MatchChoice.Prefix(PrefixMode.SOUND))
        for (offset in listOf(0, 40)) {
            val r = query(params, offset = offset)
            assertEquals(MatchKind.PREFIX, r.match)
            assertNull(r.prefixMode)
            assertNull(r.minPrefixLetters)
            assertEquals(RhymeK.K3, r.k)
        }
    }

    @Test
    fun `spelling prefix sends the mode and leaves the letter count to the server`() {
        val r = query(RhymeQueryParams(match = MatchChoice.Prefix(PrefixMode.SPELLING)), typedOnly)
        assertEquals(MatchKind.PREFIX, r.match)
        assertEquals(PrefixMode.SPELLING, r.prefixMode)
        assertNull(r.minPrefixLetters)
    }

    @Test
    fun `rhythm fit is not asked for in prefix mode`() {
        assertEquals(true, query(RhymeQueryParams(rhythmFit = true)).rhythmFit)
        assertNull(query(RhymeQueryParams(rhythmFit = true, match = MatchChoice.Prefix(PrefixMode.SOUND))).rhythmFit)
    }

    @Test
    fun `the match is the only difference between rhyme and prefix queries`() {
        val rhyme = query(RhymeQueryParams())
        val prefix = query(RhymeQueryParams(match = MatchChoice.Prefix(PrefixMode.SPELLING)))
        assertEquals(rhyme.copy(match = MatchKind.PREFIX, prefixMode = PrefixMode.SPELLING), prefix)
    }
}
