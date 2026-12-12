package dev.nymph.lyrics.app.rhyme.pattern

import dev.nymph.lyrics.model.PatternSet
import dev.nymph.lyrics.model.RhymeBand
import dev.nymph.lyrics.model.SetPick
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

class PatternSetsLegendTest {
    private fun set(vararg texts: String, score: Double = 0.87654): PatternSet = PatternSet(
        picks = texts.mapIndexed { i, t -> SetPick("s$i", PatternFx.candidate("dict:$t", t)) },
        score = score,
        weakest = 0.8,
        mean = 0.9,
        fits = texts.size,
        band = RhymeBand.STRONG,
    )

    @Test
    fun `a set row reads its picks in slot order with the score`() {
        val s = set("ready", "weather", "long")
        assertEquals("ready · weather · long", setLine(s))
        assertEquals("0.88", setScoreText(s))
    }

    @Test
    fun `plus bank adds the valid words once, comma-joined`() {
        assertEquals("ready, long", setBankText(set("ready", "Ready", "long", "4/4")))
        assertNull(setBankText(set("4/4", "R&B")))
    }
}
