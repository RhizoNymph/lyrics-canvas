package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixLimits
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.SnippetId

/** The control strip's strength threshold, sent as `min_score` (rhyme and sound prefix). */
enum class MapStrength(val minScore: Double) {
    NEAR(0.75),
    STRONG(0.85),
    PERFECT(0.95),
}

/** What the map asks for: Rhyme | Prefix, Sound | Spelling (prefix only) and the strength. */
data class MapOptions(
    val match: MatchKind = MatchKind.RHYME,
    val prefixMode: PrefixMode = PrefixMode.SOUND,
    val strength: MapStrength = MapStrength.NEAR,
) {
    /** True when the Sound | Spelling toggle applies (it is hidden for rhyme). */
    val showsPrefixMode: Boolean get() = match == MatchKind.PREFIX

    /** True when the strength threshold changes the result (spelling uses the letter count only). */
    val usesStrength: Boolean get() = !(match == MatchKind.PREFIX && prefixMode == PrefixMode.SPELLING)
}

/** The snippet a map is for. */
data class MapTarget(val canvasId: CanvasId, val snippetId: SnippetId)

/** The `POST /api/nlp/rhyme-map` body for [range] with [options]. */
fun mapRequest(target: MapTarget, range: MapRange, options: MapOptions): RhymeMapRequest = RhymeMapRequest(
    canvasId = target.canvasId,
    snippetId = target.snippetId,
    lineStart = range.start,
    lineEnd = range.end,
    match = options.match,
    prefixMode = options.prefixMode,
    minPrefixLetters = PrefixLimits.DEFAULT_LETTERS,
    minScore = options.strength.minScore,
)
