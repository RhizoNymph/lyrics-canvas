package dev.nymph.lyrics.data.repository

import dev.nymph.lyrics.data.MockServerTest
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.MapBand
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeMapErrorCode
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.SnippetId
import dev.nymph.lyrics.model.error.ApiError
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class RhymeMapRepositoryTest : MockServerTest() {
    private val repo by lazy { HttpRhymeMapRepository(api) }

    private val gridLine = """{"cells":[{"syllable":"stead","stress":1,"word_index":0},{"rest":true},{"syllable":"y","stress":0,"word_index":0}],"syllable_count":2,"raw_text":"steady"}"""
    private val body = """{"lines":[{"line_index":2,"text":"steady","words":[{"word_index":0,"text":"steady","syllable_count":2,"stress":"10"}],"grid_line":$gridLine}],
        "groups":[{"id":"g0","colour":0,"label":"EH-D-IY","members":[
            {"line_index":2,"word_start":0,"word_end":1,"text":"steady","syllables":[{"cell_index":0,"word_index":0,"syllable_index":0},{"cell_index":2,"word_index":0,"syllable_index":1}]},
            {"line_index":3,"word_start":1,"word_end":2,"text":"ready","syllables":[{"cell_index":1,"word_index":1,"syllable_index":0}],"prefix_letters":null}],
          "cohesion":0.97,"band":"perfect","syllable_count":2,"lines_covered":2}],
        "match":"prefix","prefix_mode":"spelling","elapsed_ms":3.5}"""

    @Test
    fun `map posts every request field and decodes groups and cells`() = runTest {
        enqueue(200, body)
        val request = RhymeMapRequest(CanvasId("c1"), SnippetId("s1"), 2, 4, MatchKind.PREFIX, PrefixMode.SPELLING, 3, 0.85)
        val response = (repo.map(request) as ApiResult.Success).value
        val group = response.groups.single()
        assertEquals("g0", group.id)
        assertEquals(MapBand.PERFECT, group.band)
        assertEquals(listOf(0, 2), group.members[0].syllables.map { it.cellIndex })
        assertEquals(2, group.linesCovered)
        assertEquals(MatchKind.PREFIX, response.match)
        assertEquals(PrefixMode.SPELLING, response.prefixMode)
        assertEquals(3, response.lines.single().gridLine.cells.size)
        assertRequest(
            take(),
            "POST",
            "/api/nlp/rhyme-map",
            """{"canvas_id":"c1","snippet_id":"s1","line_start":2,"line_end":4,"match":"prefix","prefix_mode":"spelling",
               "min_prefix_letters":3,"min_score":0.85}""",
        )
    }

    @Test
    fun `the default request still sends the match fields`() = runTest {
        enqueue(200, """{"lines":[],"groups":[],"match":"rhyme","prefix_mode":"sound","elapsed_ms":1.0}""")
        val response = (repo.map(RhymeMapRequest(CanvasId("c1"), SnippetId("s1"), 0, 1)) as ApiResult.Success).value
        assertTrue(response.groups.isEmpty())
        assertRequest(
            take(),
            "POST",
            "/api/nlp/rhyme-map",
            """{"canvas_id":"c1","snippet_id":"s1","line_start":0,"line_end":1,"match":"rhyme","prefix_mode":"sound","min_prefix_letters":3,"min_score":0.75}""",
        )
    }

    @Test
    fun `map_range_invalid arrives as a typed validation error and a missing snippet is not found`() = runTest {
        enqueue(422, """{"detail":{"error":"map_range_invalid","message":"no line with words"}}""")
        val error = (repo.map(RhymeMapRequest(CanvasId("c1"), SnippetId("s1"), 0, 1)) as ApiResult.Failure).error as ApiError.Validation
        assertEquals(RhymeMapErrorCode.RANGE_INVALID, RhymeMapErrorCode.parse(error.code))
        assertEquals("no line with words", error.message)
        take()
        enqueue(404, """{"detail":"Snippet not found"}""")
        assertTrue((repo.map(RhymeMapRequest(CanvasId("c1"), SnippetId("s1"), 0, 1)) as ApiResult.Failure).error is ApiError.NotFound)
    }
}
