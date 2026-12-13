package dev.nymph.lyrics.app.editor.map

import dev.nymph.lyrics.app.MainDispatcherExtension
import dev.nymph.lyrics.app.editor.map.MapAppFx.GRID
import dev.nymph.lyrics.app.editor.map.MapAppFx.ROW_LINES
import dev.nymph.lyrics.app.editor.map.MapAppFx.SONG
import dev.nymph.lyrics.app.editor.map.MapAppFx.gridLine
import dev.nymph.lyrics.logic.rhyme.map.MapEdge
import dev.nymph.lyrics.logic.rhyme.map.MapError
import dev.nymph.lyrics.logic.rhyme.map.MapOverlayState
import dev.nymph.lyrics.logic.rhyme.map.MapRangeProblem
import dev.nymph.lyrics.logic.rhyme.map.MapStatus
import dev.nymph.lyrics.logic.rhyme.map.MapStrength
import dev.nymph.lyrics.logic.rhyme.map.MapTarget
import dev.nymph.lyrics.logic.rhyme.map.SlotNotice
import dev.nymph.lyrics.logic.rhyme.pattern.BoardLine
import dev.nymph.lyrics.logic.rhyme.pattern.SlotBoard
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.logic.rhyme.pattern.WordSpan
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.SnippetId
import dev.nymph.lyrics.model.error.ApiError
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

@OptIn(ExperimentalCoroutinesApi::class)
class RhymeMapViewModelTest {
    @JvmField
    @RegisterExtension
    val main = MainDispatcherExtension()

    private val target = MapTarget(CanvasId("c1"), SnippetId("s1"))
    private val repo = FakeRhymeMapRepository()
    private val flush = FakeFlush()

    private fun vm() = RhymeMapViewModel(target, repo, flush::flush)

    private val RhymeMapViewModel.open: MapOverlayState.Open get() = state.value as MapOverlayState.Open

    /** Collects every effect for the rest of the test. */
    private fun TestScope.effects(vm: RhymeMapViewModel): MutableList<MapEffect> {
        val seen = mutableListOf<MapEffect>()
        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) { vm.effects.toList(seen) }
        return seen
    }

    @Test
    fun `a single row saves first, maps that grid line and does not open the pattern`() = runTest(main.dispatcher) {
        val vm = vm()
        val effects = effects(vm)
        assertNull(vm.openRows(ROW_LINES, 2, 2))
        assertTrue(vm.open.loading)
        advanceUntilIdle()
        assertEquals(1, flush.calls)
        val request = repo.requests.single()
        // Row 2 is grid line 1 (row 1 is blank).
        assertEquals(1 to 2, request.lineStart to request.lineEnd)
        assertEquals(MatchKind.RHYME, request.match)
        assertEquals(0.75, request.minScore)
        assertTrue(vm.open.status is MapStatus.Ready)
        assertEquals(listOf<MapEffect>(MapEffect.Saved(SONG)), effects)
    }

    @Test
    fun `two or more lines open the pattern after the save`() = runTest(main.dispatcher) {
        val vm = vm()
        val effects = effects(vm)
        vm.openRows(ROW_LINES, 0, 3)
        advanceUntilIdle()
        assertEquals(0 to 3, repo.requests.single().let { it.lineStart to it.lineEnd })
        val open = vm.open
        assertEquals(listOf(MapEffect.Saved(SONG), MapEffect.OpenPattern(open.range)), effects)
        assertEquals(listOf("g0"), open.response?.groups?.map { it.id })
    }

    @Test
    fun `rows without words are refused and nothing is sent`() = runTest(main.dispatcher) {
        val vm = vm()
        assertEquals(MapRangeProblem.NO_WORDS, vm.openRows(ROW_LINES, 1, 1))
        advanceUntilIdle()
        assertTrue(vm.state.value is MapOverlayState.Closed)
        assertEquals(0, flush.calls)
        assertTrue(repo.requests.isEmpty())
    }

    @Test
    fun `offline gives the unavailable state`() = runTest(main.dispatcher) {
        repo.onMap = { ApiResult.Failure(ApiError.NeedsConnection) }
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 0)
        advanceUntilIdle()
        assertEquals(MapStatus.Unavailable, vm.open.status)
    }

    @Test
    fun `a failed save is shown and no map is asked for`() = runTest(main.dispatcher) {
        flush.result = ApiResult.Failure(ApiError.Server(500, "down"))
        val vm = vm()
        val effects = effects(vm)
        vm.openRows(ROW_LINES, 0, 3)
        advanceUntilIdle()
        assertEquals(MapStatus.Failed(MapError.SaveFailed("down")), vm.open.status)
        assertTrue(repo.requests.isEmpty())
        assertTrue(effects.isEmpty())
    }

    @Test
    fun `map_range_invalid from the server is a typed failure`() = runTest(main.dispatcher) {
        repo.onMap = { ApiResult.Failure(ApiError.Validation(422, "no words", "map_range_invalid")) }
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 0)
        advanceUntilIdle()
        assertEquals(MapStatus.Failed(MapError.RangeInvalid("no words")), vm.open.status)
    }

    @Test
    fun `the controls re-run with their fields and do not reopen the pattern`() = runTest(main.dispatcher) {
        val vm = vm()
        val effects = effects(vm)
        vm.openRows(ROW_LINES, 0, 3)
        advanceUntilIdle()
        vm.setMatch(MatchKind.PREFIX)
        vm.setPrefixMode(PrefixMode.SPELLING)
        vm.setStrength(MapStrength.PERFECT)
        advanceUntilIdle()
        val last = repo.requests.last()
        assertEquals(MatchKind.PREFIX, last.match)
        assertEquals(PrefixMode.SPELLING, last.prefixMode)
        assertEquals(0.95, last.minScore)
        assertEquals(1, effects.count { it is MapEffect.OpenPattern })
        assertEquals(PrefixMode.SPELLING, vm.open.response?.prefixMode)
    }

    @Test
    fun `a newer request wins over a slow older one`() = runTest(main.dispatcher) {
        val gate = CompletableDeferred<Unit>()
        repo.onMap = { request ->
            if (request.minScore == 0.75) gate.await()
            ApiResult.Success(MapAppFx.response(request))
        }
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 3)
        runCurrent()
        vm.setStrength(MapStrength.STRONG)
        advanceUntilIdle()
        gate.complete(Unit)
        advanceUntilIdle()
        assertEquals(0.85, vm.open.request.minScore)
        assertTrue(vm.open.status is MapStatus.Ready)
        assertEquals(2, repo.requests.size)
    }

    @Test
    fun `edits re-run 600 ms after the last one, once, keeping the map meanwhile`() = runTest(main.dispatcher) {
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 3)
        advanceUntilIdle()
        val shown = vm.open.response
        val typed = listOf(gridLine("I keep it steady now")) + GRID.drop(1)
        vm.edited(typed.take(2) + gridLine("ready or no"))
        advanceTimeBy(300)
        vm.edited(typed)
        advanceTimeBy(599)
        runCurrent()
        assertEquals(1, repo.requests.size)
        advanceTimeBy(2)
        runCurrent()
        assertEquals(2, repo.requests.size)
        assertEquals(shown?.groups, vm.open.response?.groups)
        advanceUntilIdle()
        assertEquals(2, repo.requests.size)
        assertEquals(2, flush.calls)
    }

    @Test
    fun `an edit report with the mapped lines is no edit`() = runTest(main.dispatcher) {
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 3)
        advanceUntilIdle()
        vm.edited(GRID)
        advanceUntilIdle()
        assertEquals(1, repo.requests.size)
    }

    @Test
    fun `an edit that removes the lines closes the map`() = runTest(main.dispatcher) {
        val vm = vm()
        vm.openRows(ROW_LINES, 2, 3)
        advanceUntilIdle()
        vm.edited(GRID.take(1))
        advanceUntilIdle()
        assertTrue(vm.state.value is MapOverlayState.Closed)
    }

    @Test
    fun `close drops an in-flight map and later edits do nothing`() = runTest(main.dispatcher) {
        val gate = CompletableDeferred<Unit>()
        repo.onMap = { gate.await(); ApiResult.Success(MapAppFx.response(it)) }
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 3)
        runCurrent()
        vm.close()
        gate.complete(Unit)
        advanceUntilIdle()
        assertTrue(vm.state.value is MapOverlayState.Closed)
        vm.edited(GRID.take(1))
        advanceUntilIdle()
        assertEquals(1, repo.requests.size)
    }

    @Test
    fun `the steppers move the range, re-run and reopen the pattern on 2+ lines`() = runTest(main.dispatcher) {
        val vm = vm()
        val effects = effects(vm)
        vm.openRows(ROW_LINES, 0, 0)
        advanceUntilIdle()
        assertNull(vm.moveEdge(MapEdge.END, 1, GRID))
        advanceUntilIdle()
        assertEquals(0 to 2, repo.requests.last().let { it.lineStart to it.lineEnd })
        assertTrue(effects.last() is MapEffect.OpenPattern)
        assertEquals(MapRangeProblem.OUTSIDE_SNIPPET, vm.moveEdge(MapEdge.START, -1, GRID))
    }

    @Test
    fun `focus highlights a group`() = runTest(main.dispatcher) {
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 3)
        advanceUntilIdle()
        vm.focus("g0")
        assertEquals("g0", vm.open.focusedGroup?.id)
    }

    @Test
    fun `use as slot hands the reducer edit over and says so, or explains why not`() = runTest(main.dispatcher) {
        val vm = vm()
        vm.openRows(ROW_LINES, 0, 3)
        advanceUntilIdle()
        assertNull(vm.useAsSlot("g0", null))
        assertEquals(SlotNotice.PatternNotReady, vm.open.notice)
        val board = SlotBoard.empty(listOf(BoardLine(0, 4), BoardLine(1, 2), BoardLine(2, 3)))
        val edit = vm.useAsSlot("g0", board)
        assertEquals(SlotEdit.NewSlotFrom(mapOf(0 to WordSpan(3, 4), 1 to WordSpan(1, 2))), edit)
        assertEquals(SlotNotice.Added("A"), vm.open.notice)
        assertNull(vm.useAsSlot("g9", board))
    }

    @Test
    fun `an unchanged save is not reported again`() = runTest(main.dispatcher) {
        val vm = vm()
        val effects = effects(vm)
        vm.openRows(ROW_LINES, 0, 0)
        advanceUntilIdle()
        vm.setStrength(MapStrength.STRONG)
        advanceUntilIdle()
        assertEquals(1, effects.count { it is MapEffect.Saved })
        assertEquals(2, flush.calls)
    }
}
