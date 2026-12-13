package dev.nymph.lyrics.sync.repo

import dev.nymph.lyrics.data.repository.RhymeMapRepository
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.RhymeMapResponse
import dev.nymph.lyrics.model.SnippetId
import dev.nymph.lyrics.model.error.ApiError
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class GatedRhymeMapRepositoryTest {
    private val request = RhymeMapRequest(CanvasId("c1"), SnippetId("s1"), 0, 2)

    @Test
    fun `the map answers NeedsConnection while offline and passes through online`() = runTest {
        val online = MutableStateFlow(false)
        var calls = 0
        val repo = GatedRhymeMapRepository(
            object : RhymeMapRepository {
                override suspend fun map(request: RhymeMapRequest): ApiResult<RhymeMapResponse> =
                    ApiResult.Success(RhymeMapResponse(emptyList(), emptyList(), elapsedMs = 1.0)).also { calls++ }
            },
            OnlineGate(online),
        )
        assertEquals(ApiResult.Failure(ApiError.NeedsConnection), repo.map(request))
        assertEquals(0, calls)
        online.value = true
        assertTrue(repo.map(request) is ApiResult.Success)
        assertEquals(1, calls)
    }
}
