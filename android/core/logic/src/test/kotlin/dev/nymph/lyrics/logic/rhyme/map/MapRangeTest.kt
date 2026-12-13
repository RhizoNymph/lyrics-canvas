package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.logic.rhyme.map.MapFx.RESTS
import dev.nymph.lyrics.logic.rhyme.map.MapFx.line
import dev.nymph.lyrics.model.GridLine
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

class MapRangeTest {
    private val a = line("I keep it steady")
    private val b = line("already heavy")
    private val c = line("ready or not")

    private fun ok(check: MapRangeCheck): MapRange = (check as MapRangeCheck.Ok).range

    @Test
    fun `a single line with words is a valid range`() {
        val range = ok(mapRange(listOf(a, b), 1, 2))
        assertEquals(1 to 2, range.start to range.end)
        assertEquals(1, range.size)
    }

    @Test
    fun `ranges outside the grid, empty, too long or without words are refused`() {
        val sixteen = List(17) { line("word $it") }
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET), mapRange(listOf(a), 0, 2))
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET), mapRange(listOf(a), -1, 1))
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET), mapRange(listOf(a), 1, 1))
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.TOO_MANY_LINES), mapRange(sixteen, 0, 17))
        assertEquals(16, ok(mapRange(sixteen, 0, 16)).size)
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.NO_WORDS), mapRange(listOf(RESTS, a), 0, 1))
        assertEquals(2, ok(mapRange(listOf(RESTS, a), 0, 2)).size)
    }

    @Test
    fun `blank rows have no grid line, so rows map to grid indexes skipping them`() {
        val rows: List<GridLine?> = listOf(a, null, b, null, c)
        assertEquals(listOf(0, null, 1, null, 2), rowGridIndexes(rows))
        assertEquals(4, rowOfGridIndex(rows, 2))
        assertNull(rowOfGridIndex(rows, 3))
    }

    @Test
    fun `selected rows extend to whole grid lines and blank rows at either end drop out`() {
        val rows: List<GridLine?> = listOf(a, null, b, null, c)
        assertEquals(MapRange(1, 3), ok(mapRangeForRows(rows, 1, 4)))
        assertEquals(MapRange(1, 3), ok(mapRangeForRows(rows, 4, 1)))
        assertEquals(MapRange(0, 1), ok(mapRangeForRows(rows, 0, 0)))
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.NO_WORDS), mapRangeForRows(rows, 1, 1))
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET), mapRangeForRows(rows, 0, 5))
    }

    @Test
    fun `the steppers move either edge and keep the rules`() {
        val lines = listOf(a, b, c)
        val one = MapRange(1, 2)
        assertEquals(MapRange(0, 2), ok(one.moved(MapEdge.START, -1, lines)))
        assertEquals(MapRange(1, 3), ok(one.moved(MapEdge.END, 1, lines)))
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET), one.moved(MapEdge.START, 1, lines))
        assertEquals(MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET), MapRange(1, 3).moved(MapEdge.END, 1, lines))
        assertEquals(MapRange(2, 3), ok(MapRange(1, 3).moved(MapEdge.START, 1, lines)))
    }

    @Test
    fun `after an edit the range is cut to the lines left, or gone`() {
        assertEquals(MapRange(1, 2), MapRange(1, 3).clampedTo(listOf(a, b)))
        assertEquals(MapRange(0, 2), MapRange(0, 2).clampedTo(listOf(a, b, c)))
        assertNull(MapRange(2, 3).clampedTo(listOf(a, b)))
        assertNull(MapRange(0, 1).clampedTo(listOf(RESTS, a)))
    }
}
