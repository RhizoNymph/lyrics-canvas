package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.model.RhymeMapErrorCode
import dev.nymph.lyrics.model.error.ApiError

/** Why a rhyme map could not be shown; UI state, never thrown. */
sealed interface MapError {
    val message: String

    /** 422 `map_range_invalid`: 0 or more than 16 lines, or none with words. */
    data class RangeInvalid(override val message: String) : MapError

    /** 404: the canvas or snippet is gone or not the caller's. */
    data class NotFound(override val message: String) : MapError

    /** Any other 400 / 422. */
    data class Invalid(val status: Int, override val message: String) : MapError

    /** Saving the pending edits first failed (the server maps the saved text). */
    data class SaveFailed(override val message: String) : MapError

    /** No response: timeout, connection reset. */
    data class Network(override val message: String) : MapError

    /** 401 / 403 or 5xx. */
    data class Server(val status: Int, override val message: String) : MapError

    /** A 2xx response the app could not read. */
    data class Unexpected(override val message: String) : MapError
}

/** How a map call ended when it did not answer: unavailable (offline) or an error. */
sealed interface MapFailure {
    /** The server is unreachable (the map is server-only); nothing was sent. */
    data object Unavailable : MapFailure

    data class Failed(val error: MapError) : MapFailure
}

fun toMapFailure(error: ApiError): MapFailure = when (error) {
    ApiError.NeedsConnection -> MapFailure.Unavailable
    is ApiError.Network -> MapFailure.Failed(MapError.Network(error.message))
    is ApiError.Decoding -> MapFailure.Failed(MapError.Unexpected(error.message))
    is ApiError.NotFound -> MapFailure.Failed(MapError.NotFound(error.message))
    is ApiError.Unauthorized -> MapFailure.Failed(MapError.Server(error.status, error.message))
    is ApiError.Server -> MapFailure.Failed(MapError.Server(error.status, error.message))
    is ApiError.Validation -> when (RhymeMapErrorCode.parse(error.code)) {
        RhymeMapErrorCode.RANGE_INVALID -> MapFailure.Failed(MapError.RangeInvalid(error.message))
        null -> MapFailure.Failed(MapError.Invalid(error.status, error.message))
    }
}

/** A failed save before the map: offline saves never fail, so any failure is [MapError.SaveFailed] (or unavailable). */
fun saveFailure(error: ApiError): MapFailure = when (error) {
    ApiError.NeedsConnection -> MapFailure.Unavailable
    else -> MapFailure.Failed(MapError.SaveFailed(error.message))
}
