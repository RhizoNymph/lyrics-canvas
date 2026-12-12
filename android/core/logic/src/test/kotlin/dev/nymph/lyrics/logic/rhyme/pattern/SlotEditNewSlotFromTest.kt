package dev.nymph.lyrics.logic.rhyme.pattern

import dev.nymph.lyrics.logic.rhyme.pattern.PatternFx.board
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

/** `SlotEdit.NewSlotFrom` (the rhyme map's "Use as slot"): whole spans, one per line, through the same order rules. */
class SlotEditNewSlotFromTest {
    private val lines = PatternFx.detect().lines.map { BoardLine(it.lineIndex, it.words.size) }

    private fun assertValid(b: SlotBoard) {
        assertNull(orderViolation(b.lines, b.slots))
        assertEquals(b.slots.size, b.slots.map { it.id }.toSet().size)
    }

    @Test
    fun `a new slot from spans on an empty board holds every span`() {
        val b = SlotBoard.empty(lines).applied(SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 1 to WordSpan(1, 2))))
        assertEquals(listOf("u0{0:3-4,1:1-2}"), b.shape())
        assertTrue(b.slots.single().on)
    }

    @Test
    fun `members overlapping the spans leave their slots and the new slot goes in order`() {
        val b = board().applied(SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(7, 8), 1 to WordSpan(5, 6))))
        assertEquals(listOf("s0{0:3-4,1:1-2,2:0-1}", "s1{0:6-7,1:4-5,2:4-5}", "s2{2:5-6}", "u0{0:7-8,1:5-6}"), b.shape())
        assertValid(b)
    }

    @Test
    fun `multi-word spans are kept whole`() {
        val b = board().applied(SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(2, 4), 1 to WordSpan(0, 2))))
        assertEquals(listOf("s0{2:0-1}", "u0{0:2-4,1:0-2}"), b.shape().take(2))
        assertValid(b)
    }

    @Test
    fun `a slot that would cross another one is refused and the board is unchanged`() {
        val start = board()
        val result = applySlotEdit(start, SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(1, 2), 1 to WordSpan(5, 6))))
        val refused = result as SlotEditResult.Refused
        assertTrue(refused.reason is SlotEditRefusal.CrossesOrder)
        assertEquals(SlotId("u0"), (refused.reason as SlotEditRefusal.CrossesOrder).moved)
    }

    @Test
    fun `spans outside the pattern lines are refused`() {
        val start = board()
        assertEquals(SlotEditResult.Refused(SlotEditRefusal.NoSuchWord(7, 0)), applySlotEdit(start, SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 7 to WordSpan(0, 1)))))
        assertEquals(SlotEditResult.Refused(SlotEditRefusal.NoSuchWord(1, 5)), applySlotEdit(start, SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 1 to WordSpan(5, 9)))))
    }

    @Test
    fun `the same members as an existing slot change nothing, and no spans change nothing`() {
        val start = SlotBoard.empty(lines).applied(SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 1 to WordSpan(1, 2))))
        assertEquals(SlotEditResult.Unchanged, applySlotEdit(start, SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 1 to WordSpan(1, 2)))))
        assertEquals(SlotEditResult.Unchanged, applySlotEdit(start, SlotEdit.NewSlotFrom(emptyMap())))
    }

    @Test
    fun `a full board refuses another slot`() {
        var b = SlotBoard.empty(lines)
        for (w in 0 until 8) b = b.applied(SlotEdit.NewSlot(0, w))
        assertEquals(8, b.slots.size)
        assertEquals(SlotEditResult.Refused(SlotEditRefusal.TooManySlots), applySlotEdit(b, SlotEdit.NewSlotFrom(mapOf(1 to WordSpan(0, 1), 2 to WordSpan(0, 1)))))
    }

    @Test
    fun `new ids skip the ones in use and the counter moves on`() {
        val first = SlotBoard.empty(lines).applied(SlotEdit.NewSlot(2, 5))
        val b = first.applied(SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 1 to WordSpan(1, 2))))
        assertEquals(listOf("u1{0:3-4,1:1-2}", "u0{2:5-6}"), b.shape())
    }
}
