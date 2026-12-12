package dev.nymph.lyrics.logic.rhyme.pattern

import dev.nymph.lyrics.logic.rhyme.pattern.PatternFx.candidate
import dev.nymph.lyrics.model.PatternSet
import dev.nymph.lyrics.model.PatternSuggestResponse
import dev.nymph.lyrics.model.RhymeBand
import dev.nymph.lyrics.model.SetPick
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class PatternSetsTest {
    private val a = SlotId("s0")
    private val b = SlotId("s1")
    private val c = SlotId("s2")
    private val order = listOf(a, b, c)

    private fun set(vararg picks: Pair<String, String>, score: Double = 0.9, band: RhymeBand = RhymeBand.STRONG): PatternSet = PatternSet(
        picks = picks.map { (slot, text) -> SetPick(slot, candidate("dict:$text", text)) },
        score = score,
        weakest = score,
        mean = score,
        fits = picks.size,
        band = band,
    )

    private val full = set("s0" to "ready", "s1" to "weather", "s2" to "long")

    @Test
    fun `a set fills the tray in slot order, replacing every pick`() {
        val before = TupleTray().toggle(a, "dict:x", "x").toggle(b, "dict:y", "y")
        val tray = trayFromSet(full, order)
        assertEquals(
            mapOf(a to TuplePick("dict:ready", "ready"), b to TuplePick("dict:weather", "weather"), c to TuplePick("dict:long", "long")),
            tray.picks,
        )
        assertEquals("ready · weather · long", tray.display(order))
        assertFalse(before == tray)
    }

    @Test
    fun `picks of slots that are no longer on are left out`() {
        val tray = trayFromSet(full, listOf(a, c))
        assertEquals(setOf(a, c), tray.picks.keys)
        assertEquals("ready · long", tray.display(listOf(a, c)))
    }

    @Test
    fun `a set is in the tray when the tray holds exactly its picks`() {
        assertTrue(setInTray(trayFromSet(full, order), full, order))
        assertFalse(setInTray(trayFromSet(full, order).toggle(c, "dict:wrong", "wrong"), full, order))
        assertFalse(setInTray(TupleTray(), full, order))
    }

    @Test
    fun `set texts keep slot order and bank words are valid and unique`() {
        assertEquals(listOf("ready", "weather", "long"), setTexts(full))
        val odd = set("s0" to "Ready", "s1" to "ready", "s2" to "R&B")
        assertEquals(listOf("Ready"), setBankWords(odd))
        assertEquals(emptyList<String>(), setBankWords(set("s0" to "4/4")))
    }

    @Test
    fun `sets with a dismissed pick are hidden`() {
        val other = set("s0" to "steady", "s1" to "better", "s2" to "song")
        assertEquals(listOf(other), visibleSets(listOf(full, other), setOf("dict:weather")))
        assertEquals(listOf(full, other), visibleSets(listOf(full, other), emptySet()))
    }

    @Test
    fun `the first page carries the sets without dismissed picks`() {
        val other = set("s0" to "steady", "s1" to "better", "s2" to "song")
        val response = PatternSuggestResponse(emptyList(), emptyList(), 0, 1.0, sets = listOf(full, other))
        assertEquals(listOf(other), firstPageSets(response, setOf("dict:ready")))
        assertEquals(emptyList<PatternSet>(), firstPageSets(PatternSuggestResponse(emptyList(), emptyList(), 0, 1.0), emptySet()))
    }
}
