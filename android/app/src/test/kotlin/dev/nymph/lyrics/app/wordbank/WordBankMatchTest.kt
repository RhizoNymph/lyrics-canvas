package dev.nymph.lyrics.app.wordbank

import dev.nymph.lyrics.app.MainDispatcherExtension
import dev.nymph.lyrics.app.rhyme.match.InMemoryRhymeMatchStore
import dev.nymph.lyrics.app.rhyme.order.InMemoryRhymeOrderStore
import dev.nymph.lyrics.logic.rhyme.MatchChoice
import dev.nymph.lyrics.model.BankRhymeAnchor
import dev.nymph.lyrics.model.BankRhymeAnchorInfo
import dev.nymph.lyrics.model.BankRhymeMatch
import dev.nymph.lyrics.model.BankRhymesRequest
import dev.nymph.lyrics.model.BankRhymesResponse
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeBand
import dev.nymph.lyrics.model.error.ApiError
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.extension.RegisterExtension

/** The word bank's rhymes-with view with the Rhyme | Prefix switch ("Shares a prefix with"). */
@OptIn(ExperimentalCoroutinesApi::class)
class WordBankMatchTest {
    @JvmField
    @RegisterExtension
    val main = MainDispatcherExtension()

    private val confident = bankWord("confident")
    private val conscious = bankWord("conscious")

    private fun answer(request: BankRhymesRequest): ApiResult<BankRhymesResponse> {
        val prefix = request.match == MatchKind.PREFIX
        val spelling = prefix && request.prefixMode == PrefixMode.SPELLING
        val matches = listOf(
            BankRhymeMatch(confident, 0.9, if (spelling) 0 else 1, RhymeBand.STRONG, prefixLetters = if (spelling) 4 else null),
            BankRhymeMatch(conscious, 0.8, if (spelling) 0 else 1, RhymeBand.NEAR, prefixLetters = if (spelling) 3 else null),
        )
        return ApiResult.Success(
            BankRhymesResponse(
                BankRhymeAnchorInfo("confidence"),
                matches,
                match = request.match ?: MatchKind.RHYME,
                prefixMode = request.prefixMode ?: PrefixMode.SOUND,
            ),
        )
    }

    private fun TestScope.vm(repo: FakeWordBankRepository, store: InMemoryRhymeMatchStore = InMemoryRhymeMatchStore()): WordBankViewModel {
        val vm = WordBankViewModel(repo, FakeWordBankCanvasPort(), InMemoryRhymeOrderStore(), store)
        runCurrent()
        vm.setTab(WordBankTab.RHYMES)
        vm.setRhymeView(RhymeView.RHYMES_WITH)
        vm.setRhymesTyped("confidence")
        vm.loadRhymesWith()
        runCurrent()
        return vm
    }

    private fun repo() = FakeWordBankRepository(listOf(confident, conscious)).apply { rhymesResult = { answer(it) } }

    @Test
    fun `rhyme sends no match fields and is titled rhymes with`() = runTest(main.dispatcher) {
        val repo = repo()
        val vm = vm(repo)
        assertEquals(BankRhymesRequest.of(BankRhymeAnchor.Text("confidence")), repo.rhymeRequests.last())
        assertNull(repo.rhymeRequests.last().match)
        assertEquals("Rhymes with", vm.state.value.rhymesWith.title)
    }

    @Test
    fun `prefix by spelling refetches the shown list, retitles it and is remembered`() = runTest(main.dispatcher) {
        val store = InMemoryRhymeMatchStore()
        val repo = repo()
        val vm = vm(repo, store)
        vm.setRhymesMatch(MatchChoice.Prefix(PrefixMode.SPELLING))
        runCurrent()
        val last = repo.rhymeRequests.last()
        assertEquals(2, repo.rhymeRequests.size)
        assertEquals(MatchKind.PREFIX, last.match)
        assertEquals(PrefixMode.SPELLING, last.prefixMode)
        assertNull(last.minPrefixLetters)
        assertEquals("Shares a prefix with", vm.state.value.rhymesWith.title)
        assertEquals(MatchChoice.Prefix(PrefixMode.SPELLING), store.choice.first())
        val loaded = vm.state.value.rhymesWith.result as Remote.Loaded
        assertEquals(listOf(4, 3), loaded.value.matches.map { it.prefixLetters })
    }

    @Test
    fun `sound prefix sends only match`() = runTest(main.dispatcher) {
        val repo = repo()
        val vm = vm(repo)
        vm.setRhymesMatch(MatchChoice.Prefix(PrefixMode.SOUND))
        runCurrent()
        assertEquals(MatchKind.PREFIX, repo.rhymeRequests.last().match)
        assertNull(repo.rhymeRequests.last().prefixMode)
    }

    @Test
    fun `a change from the rhyme sheet refetches a shown list`() = runTest(main.dispatcher) {
        val store = InMemoryRhymeMatchStore()
        val repo = repo()
        vm(repo, store)
        store.save(MatchChoice.Prefix(PrefixMode.SOUND))
        runCurrent()
        assertEquals(2, repo.rhymeRequests.size)
        assertEquals(MatchKind.PREFIX, repo.rhymeRequests.last().match)
    }

    @Test
    fun `nothing is fetched for a match change before the list was asked for`() = runTest(main.dispatcher) {
        val repo = repo()
        val vm = WordBankViewModel(repo, FakeWordBankCanvasPort(), InMemoryRhymeOrderStore(), InMemoryRhymeMatchStore())
        runCurrent()
        vm.setRhymesMatch(MatchChoice.Prefix(PrefixMode.SOUND))
        runCurrent()
        assertEquals(0, repo.rhymeRequests.size)
        assertEquals("Shares a prefix with", vm.state.value.rhymesWith.title)
    }

    @Test
    fun `offline the prefix view says needs connection`() = runTest(main.dispatcher) {
        val repo = repo().apply { rhymesResult = { ApiResult.Failure(ApiError.NeedsConnection) } }
        val vm = vm(repo, InMemoryRhymeMatchStore(MatchChoice.Prefix(PrefixMode.SOUND)))
        val failed = vm.state.value.rhymesWith.result
        assertTrue(failed is Remote.Failed)
        assertEquals(MatchKind.PREFIX, repo.rhymeRequests.last().match)
    }
}
