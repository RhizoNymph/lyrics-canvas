package dev.nymph.lyrics.app.rhyme.pattern

import dev.nymph.lyrics.app.MainDispatcherExtension
import dev.nymph.lyrics.app.fakes.FakeSnippetRepository
import dev.nymph.lyrics.app.rhyme.FakeCanvasPort
import dev.nymph.lyrics.app.rhyme.match.InMemoryRhymeMatchStore
import dev.nymph.lyrics.logic.rhyme.MatchChoice
import dev.nymph.lyrics.logic.rhyme.RhymeSources
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.logic.rhyme.pattern.SlotId
import dev.nymph.lyrics.logic.rhyme.pattern.TuplePick
import dev.nymph.lyrics.logic.tags.ExpressionField
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PatternSet
import dev.nymph.lyrics.model.PatternSuggestRequest
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeBand
import dev.nymph.lyrics.model.SetPick
import dev.nymph.lyrics.model.SourceName
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

/** Pattern mode's Rhyme | Prefix columns and the ranked Sets list. */
@OptIn(ExperimentalCoroutinesApi::class)
class PatternViewModelPrefixSetsTest {
    @JvmField
    @RegisterExtension
    val main = MainDispatcherExtension()

    private val song = PatternFx.song()
    private val a = song.id
    private val seed = PatternSeed(0.6, RhymeSources(), includeRare = false, tagFilter = ExpressionField())

    /** Two sets over the slots sent, named after the request's match so a refetch is visible. */
    private fun sets(request: PatternSuggestRequest): List<PatternSet> {
        val tag = if (request.match == MatchKind.PREFIX) "p" else "r"
        return listOf(1, 2).map { n ->
            PatternSet(
                picks = request.slots.map { spec -> SetPick(spec.id!!, PatternFx.candidate("dict:$tag$n-${spec.id}")) },
                score = 0.9 - n / 10.0,
                weakest = 0.8,
                mean = 0.85,
                fits = request.slots.size,
                band = RhymeBand.NEAR,
            )
        }
    }

    private fun answering() = FakeRhymePatternRepository(
        onSuggest = { request ->
            val body = PatternFx.suggest(request)
            ApiResult.Success(
                body.copy(
                    match = request.match ?: MatchKind.RHYME,
                    prefixMode = request.prefixMode ?: PrefixMode.SOUND,
                    sets = if (request.sets == false) emptyList() else sets(request),
                ),
            )
        },
    )

    private fun TestScope.entered(
        repo: FakeRhymePatternRepository = answering(),
        store: InMemoryRhymeMatchStore = InMemoryRhymeMatchStore(),
    ): PatternViewModel {
        val vm = PatternViewModel(FakeCanvasPort(listOf(song), setOf(a)), repo, FakeSnippetRepository(), matches = store)
        vm.toggleLinePick(a)
        vm.onLineTap(a, 1, seed)
        vm.onLineTap(a, 3, seed)
        advanceUntilIdle()
        return vm
    }

    private val PatternViewModel.session: PatternSession get() = state.value.session!!

    private fun PatternViewModel.setTexts(): List<String> = session.shownSets.map { set -> set.picks.joinToString(" ") { it.candidate.text } }

    @Test
    fun `rhyme columns send no match fields and keep line matches`() = runTest(main.dispatcher) {
        val repo = answering()
        val vm = entered(repo)
        val first = repo.suggests.single()
        assertNull(first.match)
        assertNull(first.sets)
        assertTrue(first.lineMatches)
        assertEquals(31, vm.session.lineMatches.total)
    }

    @Test
    fun `switching to prefix refetches every column without line matches and is remembered`() = runTest(main.dispatcher) {
        val store = InMemoryRhymeMatchStore()
        val repo = answering()
        val vm = entered(repo, store)
        vm.setMatch(MatchChoice.Prefix(PrefixMode.SPELLING))
        advanceUntilIdle()
        val last = repo.suggests.last()
        assertEquals(2, repo.suggests.size)
        assertEquals(MatchKind.PREFIX, last.match)
        assertEquals(PrefixMode.SPELLING, last.prefixMode)
        assertFalse(last.lineMatches)
        assertEquals(emptyMap<String, Int>(), last.offsets)
        assertEquals(0, vm.session.lineMatches.total)
        assertEquals(MatchChoice.Prefix(PrefixMode.SPELLING), store.choice.first())
        assertEquals(MatchChoice.Prefix(PrefixMode.SPELLING), vm.state.value.params.match)
    }

    @Test
    fun `a choice made on the single view applies to the columns`() = runTest(main.dispatcher) {
        val store = InMemoryRhymeMatchStore()
        val repo = answering()
        val vm = entered(repo, store)
        store.save(MatchChoice.Prefix(PrefixMode.SOUND))
        advanceUntilIdle()
        assertEquals(MatchKind.PREFIX, repo.suggests.last().match)
        assertEquals(listOf("p1-s0 p1-s1", "p2-s0 p2-s1"), vm.setTexts())
    }

    @Test
    fun `sets arrive with the columns and are open by default`() = runTest(main.dispatcher) {
        val vm = entered()
        assertEquals(listOf("r1-s0 r1-s1", "r2-s0 r2-s1"), vm.setTexts())
        assertTrue(vm.state.value.setsOpen)
        vm.toggleSets()
        assertFalse(vm.state.value.setsOpen)
    }

    @Test
    fun `a slot page asks for no sets and keeps the shown ones`() = runTest(main.dispatcher) {
        val repo = answering()
        val vm = entered(repo)
        vm.loadMoreSlot(SlotId("s0"))
        advanceUntilIdle()
        assertEquals(false, repo.suggests.last().sets)
        assertEquals(listOf("r1-s0 r1-s1", "r2-s0 r2-s1"), vm.setTexts())
    }

    @Test
    fun `tapping a set replaces the tray with its picks`() = runTest(main.dispatcher) {
        val vm = entered()
        vm.togglePick(SlotId("s0"), PatternFx.candidate("dict:mine"))
        vm.useSet(vm.session.shownSets[1])
        assertEquals(
            mapOf(SlotId("s0") to TuplePick("dict:r2-s0", "r2-s0"), SlotId("s1") to TuplePick("dict:r2-s1", "r2-s1")),
            vm.session.tray.picks,
        )
        assertTrue(vm.session.isSetInTray(vm.session.shownSets[1]))
        assertFalse(vm.session.isSetInTray(vm.session.shownSets[0]))
    }

    @Test
    fun `dismissing a pick hides the sets that use it`() = runTest(main.dispatcher) {
        val vm = entered()
        vm.dismiss("dict:r1-s1")
        assertEquals(listOf("r2-s0 r2-s1"), vm.setTexts())
    }

    @Test
    fun `sets reload when the columns re-query after a slot edit`() = runTest(main.dispatcher) {
        val repo = answering()
        val vm = entered(repo)
        vm.edit(SlotEdit.Toggle(SlotId("s2")))
        advanceUntilIdle()
        assertEquals(2, repo.suggests.size)
        assertEquals(listOf("r1-s0 r1-s1 r1-s2", "r2-s0 r2-s1 r2-s2"), vm.setTexts())
    }

    @Test
    fun `no query clears the sets`() = runTest(main.dispatcher) {
        val vm = entered()
        vm.toggleSource(SourceName.NOTES)
        vm.toggleSource(SourceName.DICTIONARY)
        advanceUntilIdle()
        assertEquals(emptyList<String>(), vm.setTexts())
    }
}
