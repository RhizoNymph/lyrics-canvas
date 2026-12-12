package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.logic.rhyme.pattern.SlotBoard
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEditRefusal
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEditResult
import dev.nymph.lyrics.logic.rhyme.pattern.WordSpan
import dev.nymph.lyrics.logic.rhyme.pattern.applySlotEdit
import dev.nymph.lyrics.logic.rhyme.pattern.slotLetter
import dev.nymph.lyrics.model.MapGroup

/**
 * The slot "Use as slot" builds from [group]: the last member on each line it covers (line index
 * -> span). Null when the group covers fewer than 2 lines (the action is disabled there).
 */
fun useAsSlotSpans(group: MapGroup): Map<Int, WordSpan>? {
    val spans = group.members
        .filter { it.wordStart in 0 until it.wordEnd }
        .groupBy { it.lineIndex }
        .mapValues { (_, members) -> members.maxWith(compareBy({ it.wordEnd }, { it.wordStart })).let { WordSpan(it.wordStart, it.wordEnd) } }
    return spans.takeIf { it.size >= 2 }
}

/** What the last "Use as slot" said, for the strip's notice line. */
sealed interface SlotNotice {
    /** The slot was added to the pattern as [letter]. */
    data class Added(val letter: String) : SlotNotice

    /** The group covers one line. */
    data object NeedsTwoLines : SlotNotice

    /** The pattern for these lines is not open or still detecting. */
    data object PatternNotReady : SlotNotice

    /** A member's line is not one of the pattern's lines. */
    data object OutsidePattern : SlotNotice

    /** The pattern already has exactly this slot. */
    data object AlreadySlot : SlotNotice

    /** The slot reducer refused it (its order rules); [board] is the pattern it was checked against. */
    data class Refused(val reason: SlotEditRefusal, val board: SlotBoard) : SlotNotice
}

sealed interface UseAsSlotPlan {
    /** Send [edit] to the pattern; it becomes slot [letter]. */
    data class Apply(val edit: SlotEdit, val letter: String) : UseAsSlotPlan

    data class Blocked(val notice: SlotNotice) : UseAsSlotPlan
}

/**
 * "Use as slot" for [group] against the pattern's current [board] (null while it is not ready):
 * pre-checked with the slot reducer, so a refused edit never reaches the pattern.
 */
fun planUseAsSlot(group: MapGroup, board: SlotBoard?): UseAsSlotPlan {
    val spans = useAsSlotSpans(group) ?: return UseAsSlotPlan.Blocked(SlotNotice.NeedsTwoLines)
    if (board == null) return UseAsSlotPlan.Blocked(SlotNotice.PatternNotReady)
    if (spans.keys.any { board.line(it) == null }) return UseAsSlotPlan.Blocked(SlotNotice.OutsidePattern)
    val edit = SlotEdit.NewSlotFrom(spans)
    return when (val result = applySlotEdit(board, edit)) {
        is SlotEditResult.Applied -> {
            val index = result.board.slots.indexOfFirst { it.members == spans }
            UseAsSlotPlan.Apply(edit, slotLetter(index))
        }
        SlotEditResult.Unchanged -> UseAsSlotPlan.Blocked(SlotNotice.AlreadySlot)
        is SlotEditResult.Refused -> UseAsSlotPlan.Blocked(SlotNotice.Refused(result.reason, board))
    }
}
