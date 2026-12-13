package dev.nymph.lyrics.sync.repo

import dev.nymph.lyrics.data.repository.RhymeMapRepository
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.RhymeMapResponse
import dev.nymph.lyrics.model.error.ApiResult

/** The rhyme map needs the server: `NeedsConnection` at once while it is unreachable. */
class GatedRhymeMapRepository(private val http: RhymeMapRepository, private val gate: OnlineGate) : RhymeMapRepository {
    override suspend fun map(request: RhymeMapRequest): ApiResult<RhymeMapResponse> = gate.call { http.map(request) }
}
