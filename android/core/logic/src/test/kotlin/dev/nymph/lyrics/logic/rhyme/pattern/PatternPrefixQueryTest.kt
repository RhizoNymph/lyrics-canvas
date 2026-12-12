package dev.nymph.lyrics.logic.rhyme.pattern

import dev.nymph.lyrics.logic.rhyme.MatchChoice
import dev.nymph.lyrics.logic.rhyme.pattern.PatternFx.TARGET
import dev.nymph.lyrics.logic.rhyme.pattern.PatternFx.board
import dev.nymph.lyrics.logic.tags.ExpressionField
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

/** Pattern suggest with the Rhyme | Prefix switch, and the sets fields. */
class PatternPrefixQueryTest {
    private val sound = PatternParams(match = MatchChoice.Prefix(PrefixMode.SOUND))
    private val spelling = PatternParams(match = MatchChoice.Prefix(PrefixMode.SPELLING))

    private fun query(params: PatternParams, page: PatternPage = PatternPage.First) =
        (planPatternSuggest(TARGET, board(), params, ExpressionField(), emptySet(), page) as PatternPlan.Query).request

    @Test
    fun `rhyme sends no match fields`() {
        val r = query(PatternParams())
        assertNull(r.match)
        assertNull(r.prefixMode)
        assertNull(r.minPrefixLetters)
    }

    @Test
    fun `prefix sends match and the non-default mode on the first page and every slot page`() {
        assertEquals(MatchKind.PREFIX, query(sound).match)
        assertNull(query(sound).prefixMode)
        assertEquals(PrefixMode.SPELLING, query(spelling).prefixMode)
        val page = query(spelling, PatternPage.Slot(SlotId("s0"), 30))
        assertEquals(MatchKind.PREFIX, page.match)
        assertEquals(PrefixMode.SPELLING, page.prefixMode)
    }

    @Test
    fun `prefix mode never asks for whole-line matches`() {
        assertTrue(query(PatternParams()).lineMatches)
        assertFalse(query(sound).lineMatches)
        assertFalse(query(spelling).lineMatches)
    }

    @Test
    fun `the first page leaves sets to the server default, pages turn them off`() {
        val first = query(PatternParams())
        assertNull(first.sets)
        assertNull(first.setLimit)
        assertEquals(false, query(PatternParams(), PatternPage.Slot(SlotId("s1"), 30)).sets)
        assertEquals(false, query(PatternParams(), PatternPage.LineMatches(30)).sets)
    }

    @Test
    fun `changing the match changes the first-page query`() {
        assertEquals(query(PatternParams()).copy(match = MatchKind.PREFIX, lineMatches = false), query(sound))
    }
}
