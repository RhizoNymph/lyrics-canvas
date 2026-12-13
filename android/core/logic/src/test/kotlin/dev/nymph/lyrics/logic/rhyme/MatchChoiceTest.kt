package dev.nymph.lyrics.logic.rhyme

import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class MatchChoiceTest {
    private val sound = MatchChoice.Prefix(PrefixMode.SOUND)
    private val spelling = MatchChoice.Prefix(PrefixMode.SPELLING)

    @Test
    fun `rhyme is the default and sends no match fields`() {
        assertEquals(MatchFields(null, null), MatchChoice.DEFAULT.requestFields())
        assertEquals(MatchChoice.Rhyme, MatchChoice.DEFAULT)
        assertEquals(MatchKind.RHYME, MatchChoice.Rhyme.kind)
        assertNull(MatchChoice.Rhyme.prefixMode)
        assertFalse(MatchChoice.Rhyme.isPrefix)
    }

    @Test
    fun `sound prefix sends only match, spelling sends the mode too`() {
        assertEquals(MatchFields(MatchKind.PREFIX, null), sound.requestFields())
        assertEquals(MatchFields(MatchKind.PREFIX, PrefixMode.SPELLING), spelling.requestFields())
        assertTrue(sound.isPrefix)
        assertEquals(PrefixMode.SPELLING, spelling.prefixMode)
    }

    @Test
    fun `switching kinds keeps the prefix mode the user last chose`() {
        assertEquals(sound, MatchChoice.Rhyme.withKind(MatchKind.PREFIX))
        assertEquals(spelling, MatchChoice.Rhyme.withKind(MatchKind.PREFIX, lastMode = PrefixMode.SPELLING))
        assertEquals(MatchChoice.Rhyme, spelling.withKind(MatchKind.RHYME))
        assertEquals(spelling, spelling.withKind(MatchKind.PREFIX))
    }

    @Test
    fun `the sub-toggle only changes a prefix choice`() {
        assertEquals(spelling, sound.withMode(PrefixMode.SPELLING))
        assertEquals(MatchChoice.Rhyme, MatchChoice.Rhyme.withMode(PrefixMode.SPELLING))
    }

    @Test
    fun `stored form round-trips and unknown text reads as rhyme`() {
        for (choice in listOf(MatchChoice.Rhyme, sound, spelling)) assertEquals(choice, parseMatchChoice(choice.stored))
        assertEquals(listOf("rhyme", "prefix:sound", "prefix:spelling"), listOf(MatchChoice.Rhyme, sound, spelling).map { it.stored })
        assertEquals(MatchChoice.Rhyme, parseMatchChoice(null))
        assertEquals(MatchChoice.Rhyme, parseMatchChoice("prefix:smell"))
        assertEquals(MatchChoice.Rhyme, parseMatchChoice(""))
    }

    @Test
    fun `labels and titles`() {
        assertEquals(listOf("Rhyme", "Prefix"), MatchKind.entries.map { it.label })
        assertEquals(listOf("Sound", "Spelling"), PrefixMode.entries.map { it.label })
        assertEquals("Rhymes with", bankMatchTitle(MatchChoice.Rhyme))
        assertEquals("Shares a prefix with", bankMatchTitle(sound))
        assertEquals("Shares a prefix with", bankMatchTitle(spelling))
        assertEquals("k (rhyming syllables)", depthLabel(MatchChoice.Rhyme))
        assertEquals("k (leading syllables)", depthLabel(sound))
    }

    @Test
    fun `the highlight covers the first n letters of the text`() {
        assertEquals(PrefixHighlight("con", "fidence"), prefixHighlight("confidence", 3))
        assertEquals(PrefixHighlight("Cap", "itol"), prefixHighlight("Capitol", 3))
    }

    @Test
    fun `apostrophes, hyphens and spaces inside the prefix do not count as letters`() {
        assertEquals(PrefixHighlight("rock 'n", "' roll"), prefixHighlight("rock 'n' roll", 5))
        assertEquals(PrefixHighlight("x-ra", "y"), prefixHighlight("x-ray", 3))
        assertEquals(PrefixHighlight("don't", " stop"), prefixHighlight("don't stop", 4))
    }

    @Test
    fun `leading non-letters stay in the head and unicode letters count once`() {
        assertEquals(PrefixHighlight("'cause", ""), prefixHighlight("'cause", 5))
        assertEquals(PrefixHighlight("café", "s"), prefixHighlight("cafés", 4))
        assertEquals(PrefixHighlight("𝐀b", "c"), prefixHighlight("𝐀bc", 2))
    }

    @Test
    fun `no highlight without prefix letters, and a short text is all head`() {
        assertNull(prefixHighlight("confidence", null))
        assertNull(prefixHighlight("confidence", 0))
        assertNull(prefixHighlight("", 3))
        assertEquals(PrefixHighlight("con", ""), prefixHighlight("con", 8))
    }
}
