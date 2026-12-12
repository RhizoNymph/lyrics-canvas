package dev.nymph.lyrics.sync.repo

import dev.nymph.lyrics.data.repository.NlpRepository
import dev.nymph.lyrics.data.repository.RhymePatternRepository
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.GridData
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PatternDetectRequest
import dev.nymph.lyrics.model.PatternDetectResponse
import dev.nymph.lyrics.model.PatternSuggestRequest
import dev.nymph.lyrics.model.PatternSuggestResponse
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeSuggestRequest
import dev.nymph.lyrics.model.RhymeSuggestResponse
import dev.nymph.lyrics.model.SlotSpec
import dev.nymph.lyrics.model.SnippetId
import dev.nymph.lyrics.model.SpanRef
import dev.nymph.lyrics.model.TextAnchorRef
import dev.nymph.lyrics.model.error.ApiError
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test

/** Prefix suggestions and ranked sets stay server-only: gated offline, forwarded unchanged online. */
class GatedPrefixRequestsTest {
    private val rhyme = RhymeSuggestRequest(CanvasId("c1"), listOf(TextAnchorRef("confidence")), match = MatchKind.PREFIX, prefixMode = PrefixMode.SPELLING)
    private val pattern = PatternSuggestRequest(
        CanvasId("c1"), SnippetId("s1"), 0, 2, listOf(SlotSpec("s0", listOf(SpanRef(0, 0, 1)))),
        match = MatchKind.PREFIX, lineMatches = false, sets = false,
    )

    @Test
    fun `prefix and sets requests need a connection and pass through verbatim`() = runTest {
        val online = MutableStateFlow(false)
        val gate = OnlineGate(online)
        val seen = mutableListOf<Any>()
        val nlp = GatedNlpRepository(
            object : NlpRepository {
                override suspend fun syllabify(text: String): ApiResult<GridData> = ApiResult.Success(GridData())

                override suspend fun rhymeSuggest(request: RhymeSuggestRequest): ApiResult<RhymeSuggestResponse> {
                    seen += request
                    return ApiResult.Success(RhymeSuggestResponse(emptyList(), emptyList(), 0, 1.0, match = MatchKind.PREFIX))
                }
            },
            gate,
        )
        val patterns = GatedRhymePatternRepository(
            object : RhymePatternRepository {
                override suspend fun detect(request: PatternDetectRequest): ApiResult<PatternDetectResponse> =
                    ApiResult.Success(PatternDetectResponse(emptyList(), emptyList(), 1.0))

                override suspend fun suggest(request: PatternSuggestRequest): ApiResult<PatternSuggestResponse> {
                    seen += request
                    return ApiResult.Success(PatternSuggestResponse(emptyList(), emptyList(), 0, 1.0, match = MatchKind.PREFIX))
                }
            },
            gate,
        )
        assertEquals(ApiResult.Failure(ApiError.NeedsConnection), nlp.rhymeSuggest(rhyme))
        assertEquals(ApiResult.Failure(ApiError.NeedsConnection), patterns.suggest(pattern))
        assertEquals(emptyList<Any>(), seen)
        online.value = true
        assertEquals(MatchKind.PREFIX, (nlp.rhymeSuggest(rhyme) as ApiResult.Success).value.match)
        assertEquals(MatchKind.PREFIX, (patterns.suggest(pattern) as ApiResult.Success).value.match)
        assertEquals(listOf<Any>(rhyme, pattern), seen)
    }
}
