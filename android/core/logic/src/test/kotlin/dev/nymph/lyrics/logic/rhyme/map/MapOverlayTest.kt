package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.logic.rhyme.map.MapFx.TARGET
import dev.nymph.lyrics.logic.rhyme.map.MapFx.group
import dev.nymph.lyrics.logic.rhyme.map.MapFx.line
import dev.nymph.lyrics.logic.rhyme.map.MapFx.member
import dev.nymph.lyrics.logic.rhyme.map.MapFx.patternLine
import dev.nymph.lyrics.logic.rhyme.map.MapFx.response
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.SnippetId
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertSame
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class MapOverlayTest {
    private val lines = listOf(line("I keep it steady"), line("already heavy"), line("ready or not"))
    private val range = MapRange(0, 2)
    private val map = response(
        listOf(patternLine(0, lines[0]), patternLine(1, lines[1])),
        group("g0", 0, member(0, 3), member(1, 0), member(1, 1)),
        group("g1", 1, member(0, 1), member(1, 1)),
    )

    private fun reduce(vararg events: MapEvent, from: MapOverlayState = MapOverlayState.Closed()): MapOverlayState =
        events.fold(from) { s, e -> reduceMap(s, e) }

    private fun open(vararg events: MapEvent): MapOverlayState.Open = reduce(MapEvent.Show(TARGET, range), *events) as MapOverlayState.Open

    private fun ready(vararg events: MapEvent): MapOverlayState.Open {
        val loading = open()
        return reduce(MapEvent.Answered(loading.generation, MapAnswer.Map(map)), *events, from = loading) as MapOverlayState.Open
    }

    @Test
    fun `show opens loading on the range with a new generation and the default request`() {
        val s = open()
        assertEquals(MapStatus.Loading(null), s.status)
        assertEquals(1, s.generation)
        assertTrue(s.loading)
        assertNull(s.response)
        assertEquals(
            RhymeMapRequest(CanvasId("c1"), SnippetId("s1"), 0, 2, MatchKind.RHYME, PrefixMode.SOUND, 3, 0.75),
            s.request,
        )
    }

    @Test
    fun `the answer for the current generation is shown and an older one is dropped`() {
        val s = open()
        val stale = reduceMap(s, MapEvent.Answered(s.generation - 1, MapAnswer.Map(map)))
        assertSame(s, stale)
        val shown = reduceMap(s, MapEvent.Answered(s.generation, MapAnswer.Map(map))) as MapOverlayState.Open
        assertEquals(MapStatus.Ready(map), shown.status)
        assertEquals(map, shown.response)
        assertFalse(shown.loading)
    }

    @Test
    fun `offline answers become the unavailable state and errors the failed state`() {
        val s = open()
        val offline = reduceMap(s, MapEvent.Answered(s.generation, MapAnswer.Failure(MapFailure.Unavailable))) as MapOverlayState.Open
        assertEquals(MapStatus.Unavailable, offline.status)
        val failed = reduceMap(s, MapEvent.Answered(s.generation, MapAnswer.Failure(MapFailure.Failed(MapError.RangeInvalid("no words"))))) as MapOverlayState.Open
        assertEquals(MapStatus.Failed(MapError.RangeInvalid("no words")), failed.status)
    }

    @Test
    fun `match, prefix mode and strength re-run with a fresh map and the request follows them`() {
        val s = ready(MapEvent.SetMatch(MatchKind.PREFIX)) as MapOverlayState.Open
        assertEquals(MapStatus.Loading(null), s.status)
        assertEquals(2, s.generation)
        val spelling = reduce(MapEvent.SetPrefixMode(PrefixMode.SPELLING), MapEvent.SetStrength(MapStrength.PERFECT), from = s) as MapOverlayState.Open
        assertEquals(4, spelling.generation)
        assertEquals(MatchKind.PREFIX, spelling.request.match)
        assertEquals(PrefixMode.SPELLING, spelling.request.prefixMode)
        assertEquals(0.95, spelling.request.minScore)
        assertFalse(spelling.options.usesStrength)
        assertTrue(spelling.options.showsPrefixMode)
    }

    @Test
    fun `an unchanged option or range does not re-run`() {
        val s = ready()
        assertSame(s, reduceMap(s, MapEvent.SetMatch(MatchKind.RHYME)))
        assertSame(s, reduceMap(s, MapEvent.SetStrength(MapStrength.NEAR)))
        assertSame(s, reduceMap(s, MapEvent.SetRange(range)))
        assertSame(s, reduceMap(s, MapEvent.Show(TARGET, range)))
    }

    @Test
    fun `show on the same range after a failure re-runs`() {
        val s = open()
        val failed = reduceMap(s, MapEvent.Answered(s.generation, MapAnswer.Failure(MapFailure.Unavailable)))
        val again = reduceMap(failed, MapEvent.Show(TARGET, range)) as MapOverlayState.Open
        assertEquals(s.generation + 1, again.generation)
        assertEquals(MapStatus.Loading(null), again.status)
    }

    @Test
    fun `an edit re-runs on the clamped range and keeps the map and focus while loading`() {
        val s = ready(MapEvent.Focus("g1"))
        val edited = reduceMap(s, MapEvent.Edited(lines)) as MapOverlayState.Open
        assertEquals(MapStatus.Loading(map), edited.status)
        assertEquals(map, edited.response)
        assertEquals("g1", edited.focused)
        assertEquals(s.generation + 1, edited.generation)
        val cut = reduceMap(s, MapEvent.Edited(lines.take(1))) as MapOverlayState.Open
        assertEquals(MapRange(0, 1), cut.range)
    }

    @Test
    fun `an edit that leaves no line with words closes the overlay, keeping the options`() {
        val s = ready(MapEvent.SetStrength(MapStrength.STRONG))
        val closed = reduceMap(s, MapEvent.Edited(emptyList()))
        assertEquals(MapOverlayState.Closed(s.generation, s.options), closed)
    }

    @Test
    fun `close keeps the generation so a late answer is dropped, and reopening keeps the options`() {
        val s = open(MapEvent.SetMatch(MatchKind.PREFIX))
        val closed = reduceMap(s, MapEvent.Close)
        assertTrue(closed is MapOverlayState.Closed)
        assertSame(closed, reduceMap(closed, MapEvent.Answered(s.generation, MapAnswer.Map(map))))
        val reopened = reduceMap(closed, MapEvent.Show(TARGET, range)) as MapOverlayState.Open
        assertEquals(MatchKind.PREFIX, reopened.options.match)
        assertEquals(s.generation + 1, reopened.generation)
    }

    @Test
    fun `focus toggles on a group in the map and ignores unknown ids`() {
        val s = ready(MapEvent.Focus("g1"))
        assertEquals("g1", s.focused)
        assertEquals("g1", s.focusedGroup?.id)
        assertNull((reduceMap(s, MapEvent.Focus("g1")) as MapOverlayState.Open).focused)
        assertSame(s, reduceMap(s, MapEvent.Focus("g9")))
    }

    @Test
    fun `a new answer keeps the focus only when the same group is still there`() {
        val s = reduceMap(ready(MapEvent.Focus("g1")), MapEvent.Edited(lines)) as MapOverlayState.Open
        val same = reduceMap(s, MapEvent.Answered(s.generation, MapAnswer.Map(map))) as MapOverlayState.Open
        assertEquals("g1", same.focused)
        val s2 = reduceMap(same, MapEvent.Edited(lines)) as MapOverlayState.Open
        val other = response(map.lines, group("g0", 0, member(0, 3), member(1, 0)))
        assertNull((reduceMap(s2, MapEvent.Answered(s2.generation, MapAnswer.Map(other))) as MapOverlayState.Open).focused)
    }

    @Test
    fun `an option change drops the focus and the notice`() {
        val s = ready(MapEvent.Focus("g0"), MapEvent.Notice(SlotNotice.NeedsTwoLines))
        assertEquals(SlotNotice.NeedsTwoLines, s.notice)
        val next = reduceMap(s, MapEvent.SetMatch(MatchKind.PREFIX)) as MapOverlayState.Open
        assertNull(next.focused)
        assertNull(next.notice)
    }

    @Test
    fun `events other than show do nothing while closed except option changes`() {
        val closed = MapOverlayState.Closed()
        assertSame(closed, reduceMap(closed, MapEvent.Edited(lines)))
        assertSame(closed, reduceMap(closed, MapEvent.Focus("g0")))
        assertSame(closed, reduceMap(closed, MapEvent.Close))
        assertSame(closed, reduceMap(closed, MapEvent.SetRange(range)))
        assertEquals(MapStrength.PERFECT, reduceMap(closed, MapEvent.SetStrength(MapStrength.PERFECT)).options.strength)
    }
}
