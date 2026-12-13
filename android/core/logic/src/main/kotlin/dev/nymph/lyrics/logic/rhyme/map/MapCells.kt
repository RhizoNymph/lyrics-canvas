package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.model.GridCell
import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MapBand
import dev.nymph.lyrics.model.MapGroup
import dev.nymph.lyrics.model.MapLimits
import dev.nymph.lyrics.model.MapSyllableRef
import dev.nymph.lyrics.model.PatternLine
import dev.nymph.lyrics.model.RhymeMapResponse

/** How a coloured cell is drawn while a group is (or is not) focused. */
enum class MarkEmphasis {
    /** No group focused. */
    NORMAL,

    /** The cell's group is the focused one. */
    FOCUSED,

    /** Another group is focused. */
    DIMMED,
}

/** One coloured syllable cell: [colour] indexes the 24-colour overlay palette. */
data class CellMark(val colour: Int, val groupId: String, val emphasis: MarkEmphasis)

/**
 * True when the editor's [cells] still show the line the server mapped ([mapped]): same cell
 * count, rests in the same places and the same syllables (case and surrounding space ignored).
 */
fun cellsMatch(cells: List<GridCell>, mapped: List<GridCell>): Boolean =
    cells.size == mapped.size && cells.indices.all { i ->
        val a = cells[i]
        val b = mapped[i]
        a.isRest == b.isRest && (a.isRest || a.syllable.orEmpty().trim().equals(b.syllable.orEmpty().trim(), ignoreCase = true))
    }

/**
 * The editor cell a syllable ref points at: [MapSyllableRef.cellIndex] when the editor line still
 * matches the mapped one; otherwise the [MapSyllableRef.syllableIndex]-th cell of word
 * [MapSyllableRef.wordIndex] in the editor line (null when that word or syllable is gone).
 */
fun editorCellOf(ref: MapSyllableRef, cells: List<GridCell>, exact: Boolean): Int? {
    if (exact) return ref.cellIndex.takeIf { it in cells.indices }
    var seen = 0
    cells.forEachIndexed { i, cell ->
        if (!cell.isRest && cell.wordIndex == ref.wordIndex) {
            if (seen == ref.syllableIndex) return i
            seen++
        }
    }
    return null
}

/**
 * The marks for one editor row: grid line [gridIndex] showing [cells]. Groups outside the palette
 * (colour not in 0..23) are skipped; a cell already marked keeps its first group (the server never
 * puts a cell in two groups). A line the response does not cover gets no marks.
 */
fun mapCellMarks(response: RhymeMapResponse, gridIndex: Int, cells: List<GridCell>, focused: String?): Map<Int, CellMark> {
    val line: PatternLine = response.lines.firstOrNull { it.lineIndex == gridIndex } ?: return emptyMap()
    val exact = cellsMatch(cells, line.gridLine.cells)
    val focusExists = focused != null && response.groups.any { it.id == focused }
    val marks = LinkedHashMap<Int, CellMark>()
    for (group in response.groups) {
        if (group.colour !in 0 until MapLimits.MAX_GROUPS) continue
        val emphasis = when {
            !focusExists -> MarkEmphasis.NORMAL
            group.id == focused -> MarkEmphasis.FOCUSED
            else -> MarkEmphasis.DIMMED
        }
        for (member in group.members) {
            if (member.lineIndex != gridIndex) continue
            for (ref in member.syllables) {
                val cell = editorCellOf(ref, cells, exact) ?: continue
                marks.putIfAbsent(cell, CellMark(group.colour, group.id, emphasis))
            }
        }
    }
    return marks
}

/** A group chip of the control strip. */
data class MapChip(
    val id: String,
    val label: String,
    val colour: Int,
    val memberCount: Int,
    val band: MapBand,
    val linesCovered: Int,
    /** "Use as slot" is offered only for groups covering 2+ lines. */
    val canUseAsSlot: Boolean,
)

fun mapChips(response: RhymeMapResponse): List<MapChip> = response.groups
    .filter { it.colour in 0 until MapLimits.MAX_GROUPS }
    .map { g -> MapChip(g.id, g.label, g.colour, g.members.size, g.band, g.linesCovered, canUseAsSlot = distinctLines(g) >= 2) }

private fun distinctLines(group: MapGroup): Int = group.members.mapTo(HashSet()) { it.lineIndex }.size

/** A focused group's member as the strip lists it: "L3 steady". Lines are numbered from 1 among grid lines. */
data class MemberRow(val gridIndex: Int, val text: String)

fun memberRows(group: MapGroup): List<MemberRow> = group.members.map { MemberRow(it.lineIndex, it.text) }

/**
 * The marks of every editor row at once ([rowLines]: the grid line of each row, null for blank
 * rows, which get none), index-aligned with the rows.
 */
fun mapRowMarks(response: RhymeMapResponse?, rowLines: List<GridLine?>, focused: String?): List<Map<Int, CellMark>> {
    if (response == null) return rowLines.map { emptyMap() }
    val indexes = rowGridIndexes(rowLines)
    return rowLines.mapIndexed { row, line ->
        val gridIndex = indexes[row]
        if (line == null || gridIndex == null) emptyMap() else mapCellMarks(response, gridIndex, line.cells, focused)
    }
}
