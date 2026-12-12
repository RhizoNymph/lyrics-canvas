package dev.nymph.lyrics.app.rhyme

import dev.nymph.lyrics.app.MainDispatcherExtension
import dev.nymph.lyrics.app.fakes.FakeNlpRepository
import dev.nymph.lyrics.app.fakes.FakeSnippetRepository
import dev.nymph.lyrics.app.fakes.catSnippet
import dev.nymph.lyrics.app.rhyme.match.InMemoryRhymeMatchStore
import dev.nymph.lyrics.app.rhyme.rhythm.InMemoryRhythmFitStore
import dev.nymph.lyrics.logic.rhyme.MatchChoice
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

/** The rhyme sheet's Rhyme | Prefix switch: request fields, refetch, per-device memory, rhythm fit off. */
@OptIn(ExperimentalCoroutinesApi::class)
class RhymeViewModelMatchTest {
    @JvmField
    @RegisterExtension
    val main = MainDispatcherExtension()

    private val cat = catSnippet("s1")

    private fun TestScope.openVm(
        nlp: FakeNlpRepository,
        matches: InMemoryRhymeMatchStore = InMemoryRhymeMatchStore(),
        rhythm: InMemoryRhythmFitStore = InMemoryRhythmFitStore(),
    ): RhymeViewModel {
        val vm = RhymeViewModel(FakeCanvasPort(listOf(cat), setOf(cat.id)), nlp, FakeSnippetRepository(), rhythm = rhythm, matches = matches)
        runCurrent()
        vm.open()
        runCurrent()
        return vm
    }

    private fun TestScope.settle() {
        advanceTimeBy(151)
        runCurrent()
    }

    @Test
    fun `rhyme is the default and sends no match fields`() = runTest(main.dispatcher) {
        val nlp = FakeNlpRepository()
        val vm = openVm(nlp)
        assertNull(nlp.requests.single().match)
        assertNull(nlp.requests.single().prefixMode)
        assertEquals(MatchChoice.Rhyme, vm.state.value.params.match)
    }

    @Test
    fun `switching to prefix refetches from the first page with the match fields`() = runTest(main.dispatcher) {
        val nlp = FakeNlpRepository()
        val vm = openVm(nlp)
        vm.setMatch(MatchChoice.Prefix(PrefixMode.SPELLING))
        settle()
        assertEquals(2, nlp.requests.size)
        val last = nlp.requests.last()
        assertEquals(MatchKind.PREFIX, last.match)
        assertEquals(PrefixMode.SPELLING, last.prefixMode)
        assertEquals(0, last.offset)
    }

    @Test
    fun `the choice is remembered and a change elsewhere applies here`() = runTest(main.dispatcher) {
        val store = InMemoryRhymeMatchStore()
        val nlp = FakeNlpRepository()
        val vm = openVm(nlp, store)
        vm.setMatch(MatchChoice.Prefix(PrefixMode.SOUND))
        settle()
        assertEquals(MatchChoice.Prefix(PrefixMode.SOUND), store.choice.first())
        store.save(MatchChoice.Rhyme)
        settle()
        assertEquals(MatchChoice.Rhyme, vm.state.value.params.match)
        assertNull(nlp.requests.last().match)
    }

    @Test
    fun `a saved prefix choice is used by the first query`() = runTest(main.dispatcher) {
        val nlp = FakeNlpRepository()
        openVm(nlp, InMemoryRhymeMatchStore(MatchChoice.Prefix(PrefixMode.SOUND)))
        assertEquals(MatchKind.PREFIX, nlp.requests.last().match)
    }

    @Test
    fun `prefix hides the rhythm toggle and does not ask for rhythm fit`() = runTest(main.dispatcher) {
        val nlp = FakeNlpRepository()
        val vm = openVm(nlp, rhythm = InMemoryRhythmFitStore(true))
        assertTrue(vm.state.value.rhythmToggleShown)
        assertEquals(true, nlp.requests.last().rhythmFit)
        vm.setMatch(MatchChoice.Prefix(PrefixMode.SOUND))
        settle()
        assertFalse(vm.state.value.rhythmToggleShown)
        assertNull(nlp.requests.last().rhythmFit)
        assertTrue(vm.state.value.params.rhythmFit, "the rhythm choice itself is kept for rhyme mode")
    }

    @Test
    fun `closing the sheet keeps the match choice`() = runTest(main.dispatcher) {
        val vm = openVm(FakeNlpRepository())
        vm.setMatch(MatchChoice.Prefix(PrefixMode.SPELLING))
        vm.close()
        assertEquals(MatchChoice.Prefix(PrefixMode.SPELLING), vm.state.value.params.match)
    }
}
