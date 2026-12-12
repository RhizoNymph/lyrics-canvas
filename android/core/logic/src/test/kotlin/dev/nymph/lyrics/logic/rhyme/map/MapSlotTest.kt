package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.logic.rhyme.map.MapFx.group
import dev.nymph.lyrics.logic.rhyme.map.MapFx.member
import dev.nymph.lyrics.logic.rhyme.pattern.BoardLine
import dev.nymph.lyrics.logic.rhyme.pattern.PatternFx
import dev.nymph.lyrics.logic.rhyme.pattern.SlotBoard
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEditRefusal
import dev.nymph.lyrics.logic.rhyme.pattern.WordSpan
import dev.nymph.lyrics.logic.rhyme.pattern.applied
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

/** "Use as slot" over the pattern fixture's lines (steady|heavy|ready, pressure|weather|better, on|wrong|long). */
class MapSlotTest {
    private val lines = PatternFx.detect().lines.map { BoardLine(it.lineIndex, it.words.size) }
    private val empty = SlotBoard.empty(lines)

    @Test
    fun `the slot takes the last member on each line`() {
        val g = group("g0", 0, member(0, 3), member(0, 7), member(1, 1), member(1, 4, 6))
        assertEquals(mapOf(0 to WordSpan(7, 8), 1 to WordSpan(4, 6)), useAsSlotSpans(g))
    }

    @Test
    fun `a one-line group cannot be a slot`() {
        val g = group("g0", 0, member(0, 3), member(0, 7))
        assertNull(useAsSlotSpans(g))
        assertEquals(UseAsSlotPlan.Blocked(SlotNotice.NeedsTwoLines), planUseAsSlot(g, empty))
    }

    @Test
    fun `without a pattern board or with lines outside it the slot is not added`() {
        val g = group("g0", 0, member(0, 3), member(1, 1))
        assertEquals(UseAsSlotPlan.Blocked(SlotNotice.PatternNotReady), planUseAsSlot(g, null))
        val outside = group("g1", 0, member(0, 3), member(5, 1))
        assertEquals(UseAsSlotPlan.Blocked(SlotNotice.OutsidePattern), planUseAsSlot(outside, empty))
    }

    @Test
    fun `an accepted slot is an edit for the reducer with its letter`() {
        val g = group("g0", 0, member(0, 3), member(1, 1), member(2, 0))
        val plan = planUseAsSlot(g, empty) as UseAsSlotPlan.Apply
        assertEquals(SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 1 to WordSpan(1, 2), 2 to WordSpan(0, 1))), plan.edit)
        assertEquals("A", plan.letter)
        val after = empty.applied(plan.edit)
        assertEquals(UseAsSlotPlan.Blocked(SlotNotice.AlreadySlot), planUseAsSlot(g, after))
    }

    @Test
    fun `the letter is the slot's place among the others`() {
        val g = group("g0", 0, member(0, 7), member(1, 5))
        val plan = planUseAsSlot(g, PatternFx.board()) as UseAsSlotPlan.Apply
        assertEquals("D", plan.letter)
    }

    @Test
    fun `a slot crossing another is refused with the reducer's reason`() {
        val board = PatternFx.board()
        val g = group("g0", 0, member(0, 1), member(1, 5))
        val blocked = planUseAsSlot(g, board) as UseAsSlotPlan.Blocked
        val notice = blocked.notice as SlotNotice.Refused
        assertTrue(notice.reason is SlotEditRefusal.CrossesOrder)
        assertEquals(board, notice.board)
    }
}
