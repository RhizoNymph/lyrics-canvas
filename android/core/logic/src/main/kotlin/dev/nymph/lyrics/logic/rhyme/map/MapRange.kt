package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.logic.rhyme.lineWordCount
import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MapLimits

/**
 * Grid lines `[start, end)` of one snippet that a rhyme map covers: inside the snippet, 1..16 lines,
 * at least one with words (the server's `map_range_invalid` rules). Grid line indexes are the
 * server's `line_index` (blank editor rows have no grid line). Built only by [mapRange] and the
 * helpers below.
 */
@ConsistentCopyVisibility
data class MapRange internal constructor(val start: Int, val end: Int) {
    val size: Int get() = end - start

    operator fun contains(gridIndex: Int): Boolean = gridIndex in start until end
}

enum class MapRangeProblem {
    /** The range leaves the snippet's grid lines (or is empty). */
    OUTSIDE_SNIPPET,

    /** No line in the range has words. */
    NO_WORDS,

    /** More than [MapLimits.MAX_LINES] lines. */
    TOO_MANY_LINES,
}

sealed interface MapRangeCheck {
    data class Ok(val range: MapRange) : MapRangeCheck

    data class Invalid(val problem: MapRangeProblem) : MapRangeCheck
}

/** Grid lines `[start, end)` of [lines] as a map range. */
fun mapRange(lines: List<GridLine>, start: Int, end: Int): MapRangeCheck {
    if (start < 0 || end > lines.size || end <= start) return MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET)
    if (end - start > MapLimits.MAX_LINES) return MapRangeCheck.Invalid(MapRangeProblem.TOO_MANY_LINES)
    if ((start until end).none { lineWordCount(lines[it]) > 0 }) return MapRangeCheck.Invalid(MapRangeProblem.NO_WORDS)
    return MapRangeCheck.Ok(MapRange(start, end))
}

/** The grid line index of each editor row (null for a blank row), from the rows' grid lines. */
fun rowGridIndexes(rowLines: List<GridLine?>): List<Int?> {
    var next = 0
    return rowLines.map { line -> if (line == null) null else next++ }
}

/** The editor row showing grid line [gridIndex], or null. */
fun rowOfGridIndex(rowLines: List<GridLine?>, gridIndex: Int): Int? = rowGridIndexes(rowLines).indexOf(gridIndex).takeIf { it >= 0 }

/**
 * The editor rows `firstRow..lastRow` (inclusive, either order) as a map range. A text selection
 * counts its whole lines, so a partial selection is passed as the rows it touches; blank rows at
 * either end are left out. [rowLines] is the grid line of each row (null for blank rows).
 */
fun mapRangeForRows(rowLines: List<GridLine?>, firstRow: Int, lastRow: Int): MapRangeCheck {
    val lo = minOf(firstRow, lastRow)
    val hi = maxOf(firstRow, lastRow)
    if (lo < 0 || hi >= rowLines.size) return MapRangeCheck.Invalid(MapRangeProblem.OUTSIDE_SNIPPET)
    val indexes = rowGridIndexes(rowLines)
    val covered = (lo..hi).mapNotNull { indexes[it] }
    if (covered.isEmpty()) return MapRangeCheck.Invalid(MapRangeProblem.NO_WORDS)
    return mapRange(rowLines.filterNotNull(), covered.first(), covered.last() + 1)
}

/** Which end of the range a control strip stepper moves. */
enum class MapEdge { START, END }

/**
 * The range with its [edge] moved by [delta] lines (negative = up). START + -1 adds the line
 * above; END + 1 adds the line below; the opposite signs drop a line. Invalid results (fewer than
 * one line, past the snippet, more than 16 lines, no words) come back as [MapRangeCheck.Invalid].
 */
fun MapRange.moved(edge: MapEdge, delta: Int, lines: List<GridLine>): MapRangeCheck = when (edge) {
    MapEdge.START -> mapRange(lines, start + delta, end)
    MapEdge.END -> mapRange(lines, start, end + delta)
}

/**
 * The range after the grid changed to [lines]: cut to the lines that still exist. Null when no
 * line of it with words is left (the overlay closes).
 */
fun MapRange.clampedTo(lines: List<GridLine>): MapRange? {
    val newEnd = minOf(end, lines.size)
    return (mapRange(lines, start, newEnd) as? MapRangeCheck.Ok)?.range
}
