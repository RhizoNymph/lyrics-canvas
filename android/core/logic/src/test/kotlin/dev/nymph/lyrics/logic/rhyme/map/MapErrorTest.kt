package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.model.error.ApiError
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Test
import java.io.IOException

class MapErrorTest {
    @Test
    fun `offline is the unavailable state, not an error`() {
        assertEquals(MapFailure.Unavailable, toMapFailure(ApiError.NeedsConnection))
        assertEquals(MapFailure.Unavailable, saveFailure(ApiError.NeedsConnection))
    }

    @Test
    fun `map_range_invalid is typed and other failures keep their kind`() {
        assertEquals(MapFailure.Failed(MapError.RangeInvalid("no words")), toMapFailure(ApiError.Validation(422, "no words", "map_range_invalid")))
        assertEquals(MapFailure.Failed(MapError.Invalid(422, "bad")), toMapFailure(ApiError.Validation(422, "bad")))
        assertEquals(MapFailure.Failed(MapError.NotFound("Snippet not found")), toMapFailure(ApiError.NotFound("Snippet not found")))
        assertEquals(MapFailure.Failed(MapError.Server(500, "boom")), toMapFailure(ApiError.Server(500, "boom")))
        assertEquals(MapFailure.Failed(MapError.Server(401, "Not authorized")), toMapFailure(ApiError.Unauthorized(401, null)))
        assertEquals(MapFailure.Failed(MapError.Network("reset")), toMapFailure(ApiError.Network(IOException("reset"))))
    }

    @Test
    fun `a failed save before the map is its own error`() {
        assertEquals(MapFailure.Failed(MapError.SaveFailed("Server error (500)")), saveFailure(ApiError.Server(500, null)))
    }
}
