package dev.nymph.lyrics.app.editor.map

import dev.nymph.lyrics.app.fakes.snippet
import dev.nymph.lyrics.data.repository.RhymeMapRepository
import dev.nymph.lyrics.model.GridCell
import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MapBand
import dev.nymph.lyrics.model.MapGroup
import dev.nymph.lyrics.model.MapMember
import dev.nymph.lyrics.model.MapSyllableRef
import dev.nymph.lyrics.model.PatternLine
import dev.nymph.lyrics.model.PatternWord
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.RhymeMapResponse
import dev.nymph.lyrics.model.Snippet
import dev.nymph.lyrics.model.error.ApiResult

/** Answers map calls through a handler (which may suspend); records every request. */
class FakeRhymeMapRepository(
    var onMap: suspend (RhymeMapRequest) -> ApiResult<RhymeMapResponse> = { ApiResult.Success(MapAppFx.response(it)) },
) : RhymeMapRepository {
    val requests = mutableListOf<RhymeMapRequest>()

    override suspend fun map(request: RhymeMapRequest): ApiResult<RhymeMapResponse> {
        requests += request
        return onMap(request)
    }
}

/** The editor's save before mapping: counts calls and answers [result]. */
class FakeFlush(var result: ApiResult<Snippet> = ApiResult.Success(MapAppFx.SONG)) {
    var calls = 0

    suspend fun flush(): ApiResult<Snippet> {
        calls++
        return result
    }
}

object MapAppFx {
    val TEXTS = listOf("I keep it steady", "", "already heavy", "ready or not")

    fun gridLine(text: String): GridLine {
        val words = text.split(" ").filter { it.isNotEmpty() }
        return GridLine(words.mapIndexed { i, w -> GridCell(syllable = w, stress = 1, wordIndex = i) }, words.size, text)
    }

    /** Editor rows: row 1 is blank (no grid line). */
    val ROW_LINES: List<GridLine?> = TEXTS.map { if (it.isEmpty()) null else gridLine(it) }
    val GRID: List<GridLine> = ROW_LINES.filterNotNull()

    val SONG: Snippet = snippet("s1", TEXTS.joinToString("\n"), GRID)

    /** g0 on grid lines 0 and 1 (steady / heavy) for any request; lines from the request's range. */
    fun response(request: RhymeMapRequest): RhymeMapResponse {
        val lines = (request.lineStart until request.lineEnd).filter { it < GRID.size }.map { i ->
            val grid = GRID[i]
            PatternLine(i, grid.rawText, grid.rawText.split(" ").mapIndexed { w, t -> PatternWord(w, t, 1, "1") }, grid)
        }
        val members = listOf(MapMember(0, 3, 4, "steady", listOf(MapSyllableRef(3, 3, 0))), MapMember(1, 1, 2, "heavy", listOf(MapSyllableRef(1, 1, 0))))
            .filter { it.lineIndex in request.lineStart until request.lineEnd }
        val groups = if (members.size >= 2) listOf(MapGroup("g0", 0, "EH-D-IY", members, 0.9, MapBand.STRONG, 1, 2)) else emptyList()
        return RhymeMapResponse(lines, groups, request.match, request.prefixMode, 1.0)
    }
}
