package dev.nymph.lyrics.app.editor.map

import dev.nymph.lyrics.app.editor.map.MapAppFx.ROW_LINES
import dev.nymph.lyrics.logic.rhyme.map.MapError
import dev.nymph.lyrics.logic.rhyme.map.MapOptions
import dev.nymph.lyrics.logic.rhyme.map.MapRangeCheck
import dev.nymph.lyrics.logic.rhyme.map.MapRangeProblem
import dev.nymph.lyrics.logic.rhyme.map.MapStatus
import dev.nymph.lyrics.logic.rhyme.map.SlotNotice
import dev.nymph.lyrics.logic.rhyme.map.mapRangeForRows
import dev.nymph.lyrics.logic.rhyme.pattern.BoardLine
import dev.nymph.lyrics.logic.rhyme.pattern.SlotBoard
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEditRefusal
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEditResult
import dev.nymph.lyrics.logic.rhyme.pattern.SlotId
import dev.nymph.lyrics.logic.rhyme.pattern.applySlotEdit
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeMapResponse
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

class MapMessagesTest {
    private val empty = RhymeMapResponse(emptyList(), emptyList(), elapsedMs = 1.0)

    @Test
    fun `range labels number lines as the editor rows, blank rows included`() {
        val all = (mapRangeForRows(ROW_LINES, 0, 3) as MapRangeCheck.Ok).range
        assertEquals("Lines 1–4", mapRangeLabel(all, ROW_LINES))
        val one = (mapRangeForRows(ROW_LINES, 2, 2) as MapRangeCheck.Ok).range
        assertEquals("Line 3", mapRangeLabel(one, ROW_LINES))
        assertEquals(4, rowNumber(2, ROW_LINES))
    }

    @Test
    fun `status lines say what is going on, and nothing when groups are shown`() {
        assertEquals("Mapping…", mapStatusText(MapStatus.Loading(null), MapOptions()))
        assertNull(mapStatusText(MapStatus.Loading(empty), MapOptions()))
        assertEquals("The rhyme map needs connection.", mapStatusText(MapStatus.Unavailable, MapOptions()))
        assertEquals("These lines can't be mapped (bad).", mapStatusText(MapStatus.Failed(MapError.RangeInvalid("bad")), MapOptions()))
        assertEquals("Save your edits first: down", mapStatusText(MapStatus.Failed(MapError.SaveFailed("down")), MapOptions()))
        assertEquals("No rhymes in these lines at this strength.", mapStatusText(MapStatus.Ready(empty), MapOptions()))
        assertEquals("No shared prefixes in these lines.", mapStatusText(MapStatus.Ready(empty), MapOptions(MatchKind.PREFIX, PrefixMode.SPELLING)))
        assertEquals("No shared prefixes in these lines at this strength.", mapStatusText(MapStatus.Ready(empty), MapOptions(MatchKind.PREFIX)))
    }

    @Test
    fun `range problems and slot notices read as sentences`() {
        assertEquals("The map covers at most 16 lines.", mapRangeProblemText(MapRangeProblem.TOO_MANY_LINES))
        assertEquals("Added to the pattern as slot B.", slotNoticeText(SlotNotice.Added("B"), ROW_LINES))
        val lines = listOf(BoardLine(0, 4), BoardLine(1, 2))
        val board = (applySlotEdit(SlotBoard.empty(lines), SlotEdit.NewSlot(0, 3)) as SlotEditResult.Applied).board
        // Grid line 1 is editor row 3.
        val crossing = SlotNotice.Refused(SlotEditRefusal.CrossesOrder(1, SlotId("u1"), SlotId("u0")), board)
        assertEquals("That slot would cross A on line 3.", slotNoticeText(crossing, ROW_LINES))
        assertEquals("A pattern has at most 8 slots.", slotNoticeText(SlotNotice.Refused(SlotEditRefusal.TooManySlots, board), ROW_LINES))
    }
}
