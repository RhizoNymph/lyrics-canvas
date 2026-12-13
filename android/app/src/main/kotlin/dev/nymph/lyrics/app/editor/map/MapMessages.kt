package dev.nymph.lyrics.app.editor.map

import dev.nymph.lyrics.app.rhyme.pattern.refusalText
import dev.nymph.lyrics.logic.rhyme.map.MapError
import dev.nymph.lyrics.logic.rhyme.map.MapOptions
import dev.nymph.lyrics.logic.rhyme.map.MapRange
import dev.nymph.lyrics.logic.rhyme.map.MapRangeProblem
import dev.nymph.lyrics.logic.rhyme.map.MapStatus
import dev.nymph.lyrics.logic.rhyme.map.MapStrength
import dev.nymph.lyrics.logic.rhyme.map.SlotNotice
import dev.nymph.lyrics.logic.rhyme.map.rowOfGridIndex
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEditRefusal
import dev.nymph.lyrics.logic.rhyme.pattern.slotLetter
import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MapLimits
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode

fun mapRangeProblemText(problem: MapRangeProblem): String = when (problem) {
    MapRangeProblem.OUTSIDE_SNIPPET -> "Those lines are not in the snippet."
    MapRangeProblem.NO_WORDS -> "Pick lines with words."
    MapRangeProblem.TOO_MANY_LINES -> "The map covers at most ${MapLimits.MAX_LINES} lines."
}

/** The status line under the strip; null when the map is shown and has groups. */
fun mapStatusText(status: MapStatus, options: MapOptions): String? = when (status) {
    is MapStatus.Loading -> if (status.previous == null) "Mapping…" else null
    MapStatus.Unavailable -> "The rhyme map needs connection."
    is MapStatus.Failed -> when (val e = status.error) {
        is MapError.RangeInvalid -> "These lines can't be mapped (${e.message})."
        is MapError.SaveFailed -> "Save your edits first: ${e.message}"
        is MapError.NotFound -> "This snippet is gone."
        else -> "Rhyme map failed: ${e.message}"
    }
    is MapStatus.Ready -> if (status.response.groups.isEmpty()) emptyText(options) else null
}

private fun emptyText(options: MapOptions): String = when {
    options.match == MatchKind.RHYME -> "No rhymes in these lines at this strength."
    options.prefixMode == PrefixMode.SPELLING -> "No shared prefixes in these lines."
    else -> "No shared prefixes in these lines at this strength."
}

fun strengthLabel(strength: MapStrength): String = when (strength) {
    MapStrength.NEAR -> "Near"
    MapStrength.STRONG -> "Strong"
    MapStrength.PERFECT -> "Perfect"
}

/** "Line 3" / "Lines 3–6", numbered as the editor rows are ([rowLines]: grid line per row, null for blank rows). */
fun mapRangeLabel(range: MapRange, rowLines: List<GridLine?>): String {
    val first = (rowOfGridIndex(rowLines, range.start) ?: range.start) + 1
    val last = (rowOfGridIndex(rowLines, range.end - 1) ?: (range.end - 1)) + 1
    return if (first == last) "Line $first" else "Lines $first–$last"
}

/** The editor row number (from 1) of grid line [gridIndex]. */
fun rowNumber(gridIndex: Int, rowLines: List<GridLine?>): Int = (rowOfGridIndex(rowLines, gridIndex) ?: gridIndex) + 1

/** What the last "Use as slot" said; [rowLines] numbers the lines as the editor does. */
fun slotNoticeText(notice: SlotNotice, rowLines: List<GridLine?>): String = when (notice) {
    is SlotNotice.Added -> "Added to the pattern as slot ${notice.letter}."
    SlotNotice.NeedsTwoLines -> "A slot needs members on 2 or more lines."
    SlotNotice.PatternNotReady -> "The pattern for these lines is still loading; try again in a moment."
    SlotNotice.OutsidePattern -> "Those lines are not in the open pattern."
    SlotNotice.AlreadySlot -> "The pattern already has that slot."
    is SlotNotice.Refused -> when (val reason = notice.reason) {
        is SlotEditRefusal.CrossesOrder -> {
            val other = notice.board.indexOf(reason.other).takeIf { it >= 0 }?.let { slotLetter(it) } ?: reason.other.value
            "That slot would cross $other on line ${rowNumber(reason.lineIndex, rowLines)}."
        }
        else -> refusalText(reason, notice.board)
    }
}
