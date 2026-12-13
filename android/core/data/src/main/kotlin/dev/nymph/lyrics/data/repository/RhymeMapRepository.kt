package dev.nymph.lyrics.data.repository

import dev.nymph.lyrics.data.ApiClient
import dev.nymph.lyrics.data.HttpMethod
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.RhymeMapResponse
import dev.nymph.lyrics.model.error.ApiResult

/** The rhyme map of 1..16 lines of a snippet (`POST /api/nlp/rhyme-map`); server-only. */
interface RhymeMapRepository {
    suspend fun map(request: RhymeMapRequest): ApiResult<RhymeMapResponse>
}

class HttpRhymeMapRepository(private val api: ApiClient) : RhymeMapRepository {
    override suspend fun map(request: RhymeMapRequest): ApiResult<RhymeMapResponse> = api.send(
        HttpMethod.POST,
        listOf("api", "nlp", "rhyme-map"),
        request,
        RhymeMapRequest.serializer(),
        RhymeMapResponse.serializer(),
    )
}
