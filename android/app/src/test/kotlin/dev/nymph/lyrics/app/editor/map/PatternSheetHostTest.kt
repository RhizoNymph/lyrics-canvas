package dev.nymph.lyrics.app.editor.map

import dev.nymph.lyrics.app.MainDispatcherExtension
import dev.nymph.lyrics.app.fakes.FakeSnippetRepository
import dev.nymph.lyrics.app.rhyme.FakeCanvasPort
import dev.nymph.lyrics.app.rhyme.pattern.FakeRhymePatternRepository
import dev.nymph.lyrics.app.rhyme.pattern.PatternFx
import dev.nymph.lyrics.app.rhyme.pattern.PatternSeed
import dev.nymph.lyrics.app.rhyme.pattern.PatternViewModel
import dev.nymph.lyrics.logic.rhyme.RhymeSources
import dev.nymph.lyrics.logic.rhyme.map.MapRange
import dev.nymph.lyrics.logic.rhyme.map.MapRangeCheck
import dev.nymph.lyrics.logic.rhyme.map.mapRange
import dev.nymph.lyrics.logic.rhyme.pattern.RangeProblem
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.logic.rhyme.pattern.WordSpan
import dev.nymph.lyrics.logic.tags.ExpressionField
import dev.nymph.lyrics.model.SnippetId
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

/** The rhyme map's bridge to pattern mode: `PatternViewModel.enterRange` and [PatternSheetHost]. */
@OptIn(ExperimentalCoroutinesApi::class)
class PatternSheetHostTest {
    @JvmField
    @RegisterExtension
    val main = MainDispatcherExtension()

    private val song = PatternFx.song()
    private val repo = FakeRhymePatternRepository()
    private val seed = PatternSeed(0.6, RhymeSources(), includeRare = false, tagFilter = ExpressionField("", 0))
    private val grid = PatternFx.TEXTS.map { PatternFx.gridLine(it) }

    private fun range(start: Int, end: Int): MapRange = (mapRange(grid, start, end) as MapRangeCheck.Ok).range

    private fun patternVm() = PatternViewModel(FakeCanvasPort(listOf(song), emptySet()), repo, FakeSnippetRepository())

    @Test
    fun `opening the pattern detects the map's lines and shows the sheet`() = runTest(main.dispatcher) {
        val pattern = patternVm()
        val host = PatternSheetHost(pattern) { seed }
        assertNull(host.openPattern(song.id, range(1, 4)))
        assertTrue(host.sheetOpen)
        advanceUntilIdle()
        val detect = repo.detects.single()
        assertEquals(1 to 4, detect.lineStart to detect.lineEnd)
        assertEquals(0.6, pattern.state.value.params.minScore)
        assertNotNull(host.board(song.id))
        assertNull(host.board(SnippetId("other")))
    }

    @Test
    fun `the same range keeps the session and its edits`() = runTest(main.dispatcher) {
        val pattern = patternVm()
        val host = PatternSheetHost(pattern) { seed }
        host.openPattern(song.id, range(1, 4))
        advanceUntilIdle()
        host.addSlot(SlotEdit.NewSlotFrom(mapOf(1 to WordSpan(0, 1), 2 to WordSpan(0, 1))))
        val slots = host.board(song.id)!!.slots.size
        host.hideSheet()
        assertFalse(host.sheetOpen)
        host.openPattern(song.id, range(1, 4))
        advanceUntilIdle()
        assertEquals(1, repo.detects.size)
        assertEquals(slots, host.board(song.id)!!.slots.size)
        assertTrue(host.sheetOpen)
    }

    @Test
    fun `use as slot goes through the slot reducer`() = runTest(main.dispatcher) {
        val pattern = patternVm()
        val host = PatternSheetHost(pattern) { seed }
        host.openPattern(song.id, range(1, 4))
        advanceUntilIdle()
        val before = host.board(song.id)!!.slots.size
        host.addSlot(SlotEdit.NewSlotFrom(mapOf(1 to WordSpan(0, 1), 2 to WordSpan(0, 1))))
        val board = host.board(song.id)!!
        assertEquals(before + 1, board.slots.size)
        assertTrue(board.slots.any { it.members == mapOf(1 to WordSpan(0, 1), 2 to WordSpan(0, 1)) })
    }

    @Test
    fun `ranges pattern mode cannot use are refused without opening the sheet`() = runTest(main.dispatcher) {
        val pattern = patternVm()
        val host = PatternSheetHost(pattern) { seed }
        assertEquals(RangeProblem.TOO_FEW_LINES, host.openPattern(song.id, range(1, 2)))
        assertEquals(RangeProblem.OUTSIDE_SNIPPET, host.openPattern(SnippetId("gone"), range(1, 3)))
        assertFalse(host.sheetOpen)
        assertTrue(repo.detects.isEmpty())
    }

    @Test
    fun `release ends only the session the map started`() = runTest(main.dispatcher) {
        val pattern = patternVm()
        val host = PatternSheetHost(pattern) { seed }
        host.release()
        assertNull(pattern.state.value.session)
        host.openPattern(song.id, range(1, 4))
        advanceUntilIdle()
        assertNotNull(pattern.state.value.session)
        host.release()
        assertNull(pattern.state.value.session)
        assertFalse(host.sheetOpen)
    }
}
