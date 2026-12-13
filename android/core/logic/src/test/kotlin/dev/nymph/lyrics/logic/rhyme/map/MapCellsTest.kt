package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.logic.rhyme.map.MapFx.SPLIT
import dev.nymph.lyrics.logic.rhyme.map.MapFx.group
import dev.nymph.lyrics.logic.rhyme.map.MapFx.line
import dev.nymph.lyrics.logic.rhyme.map.MapFx.member
import dev.nymph.lyrics.logic.rhyme.map.MapFx.patternLine
import dev.nymph.lyrics.logic.rhyme.map.MapFx.ref
import dev.nymph.lyrics.logic.rhyme.map.MapFx.response
import dev.nymph.lyrics.model.GridCell
import dev.nymph.lyrics.model.MapBand
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class MapCellsTest {
    private val first = line("I keep it steady")
    private val second = line("already heavy")

    /** g0: steady (0:3), already (1:0), heavy (1:1); g1: keep (0:1), it (0:2) on one line. */
    private val map = response(
        listOf(patternLine(0, first), patternLine(1, second)),
        group("g0", 0, member(0, 3), member(1, 0), member(1, 1)),
        group("g1", 5, member(0, 1), member(0, 2)),
    )

    @Test
    fun `member syllables colour their cells with the group colour`() {
        val marks = mapCellMarks(map, 0, first.cells, focused = null)
        assertEquals(mapOf(1 to CellMark(5, "g1", MarkEmphasis.NORMAL), 2 to CellMark(5, "g1", MarkEmphasis.NORMAL), 3 to CellMark(0, "g0", MarkEmphasis.NORMAL)), marks)
        assertEquals(setOf(0, 1), mapCellMarks(map, 1, second.cells, null).keys)
    }

    @Test
    fun `a focused group is emphasised and the others dimmed, an unknown focus changes nothing`() {
        val marks = mapCellMarks(map, 0, first.cells, focused = "g0")
        assertEquals(MarkEmphasis.FOCUSED, marks.getValue(3).emphasis)
        assertEquals(MarkEmphasis.DIMMED, marks.getValue(1).emphasis)
        assertTrue(mapCellMarks(map, 0, first.cells, focused = "g7").values.all { it.emphasis == MarkEmphasis.NORMAL })
    }

    @Test
    fun `lines the map does not cover get no marks`() {
        assertTrue(mapCellMarks(map, 2, first.cells, null).isEmpty())
    }

    @Test
    fun `cell indexes count rests and multi-syllable words colour each cell`() {
        val split = response(
            listOf(patternLine(0, SPLIT)),
            group("g0", 3, member(0, 0, text = "steady", syllables = listOf(ref(0, 0, 0), ref(1, 0, 1))), member(0, 1, text = "ready", syllables = listOf(ref(3, 1, 0), ref(4, 1, 1)))),
        )
        assertEquals(setOf(0, 1, 3, 4), mapCellMarks(split, 0, SPLIT.cells, null).keys)
    }

    @Test
    fun `when the editor line moved on, cells are found by word and syllable instead`() {
        val split = response(
            listOf(patternLine(0, SPLIT)),
            group("g0", 3, member(0, 1, text = "ready", syllables = listOf(ref(3, 1, 0), ref(4, 1, 1)))),
        )
        // The user removed the rest: "ready" now sits in cells 2 and 3.
        val now = SPLIT.cells.filterNot { it.isRest }
        assertFalse(cellsMatch(now, SPLIT.cells))
        assertEquals(setOf(2, 3), mapCellMarks(split, 0, now, null).keys)
        // The word lost a syllable: only the one still there is coloured.
        val shorter = listOf(GridCell("stead", 1, 0), GridCell("y", 0, 0), GridCell("ready", 1, 1))
        assertEquals(setOf(2), mapCellMarks(split, 0, shorter, null).keys)
    }

    @Test
    fun `cells match ignoring case and surrounding space but not rests or syllables`() {
        assertTrue(cellsMatch(listOf(GridCell(" Stead", 1, 0)), listOf(GridCell("stead", 0, 0))))
        assertFalse(cellsMatch(listOf(GridCell.REST), listOf(GridCell("stead", 0, 0))))
        assertFalse(cellsMatch(listOf(GridCell("stead", 1, 0)), listOf(GridCell("steady", 1, 0))))
        assertTrue(cellsMatch(listOf(GridCell.REST), listOf(GridCell.REST)))
    }

    @Test
    fun `out-of-range cells and groups outside the palette are skipped`() {
        val bad = response(
            listOf(patternLine(0, first)),
            group("g0", 24, member(0, 0), member(0, 1)),
            group("g1", 2, member(0, 3, syllables = listOf(ref(3), ref(9, 3, 1)))),
        )
        assertEquals(mapOf(3 to CellMark(2, "g1", MarkEmphasis.NORMAL)), mapCellMarks(bad, 0, first.cells, null))
        assertEquals(listOf("g1"), mapChips(bad).map { it.id })
    }

    @Test
    fun `a cell keeps its first group`() {
        val overlapping = response(listOf(patternLine(0, first)), group("g0", 0, member(0, 3)), group("g1", 1, member(0, 3)))
        assertEquals("g0", mapCellMarks(overlapping, 0, first.cells, null).getValue(3).groupId)
    }

    @Test
    fun `chips carry label, count, band and whether the group spans two lines`() {
        val chips = mapChips(map)
        assertEquals(listOf("g0", "g1"), chips.map { it.id })
        val g0 = chips[0]
        assertEquals(3, g0.memberCount)
        assertEquals(MapBand.STRONG, g0.band)
        assertEquals(2, g0.linesCovered)
        assertTrue(g0.canUseAsSlot)
        assertFalse(chips[1].canUseAsSlot)
        assertEquals("G0", g0.label)
    }

    @Test
    fun `member rows list each member with its line`() {
        assertEquals(listOf(MemberRow(0, "w0.3"), MemberRow(1, "w1.0"), MemberRow(1, "w1.1")), memberRows(map.groups[0]))
        assertNull(map.groups.firstOrNull { it.id == "g9" })
    }
}

class MapRowMarksTest {
    @Test
    fun `row marks skip blank rows and follow grid indexes`() {
        val first = line("I keep it steady")
        val second = line("already heavy")
        val map = response(listOf(patternLine(0, first), patternLine(1, second)), group("g0", 4, member(0, 3), member(1, 0)))
        val marks = mapRowMarks(map, listOf(first, null, second), focused = null)
        assertEquals(listOf(setOf(3), emptySet(), setOf(0)), marks.map { it.keys })
        assertEquals(listOf(emptyMap<Int, CellMark>(), emptyMap()), mapRowMarks(null, listOf(first, null), null))
    }
}
