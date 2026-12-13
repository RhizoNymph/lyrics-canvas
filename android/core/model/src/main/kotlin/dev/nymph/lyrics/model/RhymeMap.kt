package dev.nymph.lyrics.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Mirrors of the rhyme-map contract (backend/app/schemas/rhyme_map.py, docs/features/rhyme_map.md):
 * the syllables that rhyme (or share a prefix) across 1..16 consecutive lines of one snippet.
 */
object MapLimits {
    /** A map range holds 1..16 lines; one line maps internal rhymes. */
    const val MIN_LINES: Int = 1
    const val MAX_LINES: Int = 16

    /** At most this many groups; `colour` is 0 until MAX_GROUPS - 1. */
    const val MAX_GROUPS: Int = 24

    /** `min_score` default and floor (rhyme and sound prefix). */
    const val MIN_SCORE: Double = 0.75
    const val MIN_SCORE_FLOOR: Double = 0.3
}

/** Body of `POST /api/nlp/rhyme-map`. */
@Serializable
data class RhymeMapRequest(
    @SerialName("canvas_id") val canvasId: CanvasId,
    @SerialName("snippet_id") val snippetId: SnippetId,
    @SerialName("line_start") val lineStart: Int,
    /** Exclusive. */
    @SerialName("line_end") val lineEnd: Int,
    val match: MatchKind = MatchKind.RHYME,
    @SerialName("prefix_mode") val prefixMode: PrefixMode = PrefixMode.SOUND,
    /** Spelling mode only, 2..8. */
    @SerialName("min_prefix_letters") val minPrefixLetters: Int = PrefixLimits.DEFAULT_LETTERS,
    /** 0.3..1.0; rhyme and sound prefix (spelling uses [minPrefixLetters]). */
    @SerialName("min_score") val minScore: Double = MapLimits.MIN_SCORE,
    val weights: ScoreWeights? = null,
    val dialect: DialectMap? = null,
)

/** One grid syllable cell to colour. */
@Serializable
data class MapSyllableRef(
    /** Index into that line's `grid_line.cells` (rest cells count). */
    @SerialName("cell_index") val cellIndex: Int,
    /** Words only (rests excluded), as [PatternWord.wordIndex]. */
    @SerialName("word_index") val wordIndex: Int,
    /** Within the word. */
    @SerialName("syllable_index") val syllableIndex: Int,
)

/** A group member: a word range of one line plus the cells to colour. */
@Serializable
data class MapMember(
    @SerialName("line_index") val lineIndex: Int,
    @SerialName("word_start") val wordStart: Int,
    @SerialName("word_end") val wordEnd: Int,
    val text: String,
    /** Left to right; at least one. */
    val syllables: List<MapSyllableRef>,
    /** Spelling mode: shared leading letters. */
    @SerialName("prefix_letters") val prefixLetters: Int? = null,
) {
    val ref: SpanRef get() = SpanRef(lineIndex, wordStart, wordEnd)
}

/** A map group's band; loose groups are never returned. */
@Serializable
enum class MapBand {
    @SerialName("perfect") PERFECT,
    @SerialName("strong") STRONG,
    @SerialName("near") NEAR,
    ;

    val rhymeBand: RhymeBand
        get() = when (this) {
            PERFECT -> RhymeBand.PERFECT
            STRONG -> RhymeBand.STRONG
            NEAR -> RhymeBand.NEAR
        }
}

@Serializable
data class MapGroup(
    /** "g0", "g1", ... in response order. */
    val id: String,
    /** 0..23 = position in response order; index into the overlay palette. */
    val colour: Int,
    /** Rhyme: rhyme key of the medoid joined by "-"; sound: first syllables; spelling: shared letters. */
    val label: String,
    /** Reading order (line, then word start); at least 2. */
    val members: List<MapMember>,
    /** Mean pairwise score. */
    val cohesion: Double,
    val band: MapBand,
    /** Syllables coloured per member (max over members). */
    @SerialName("syllable_count") val syllableCount: Int,
    /** Distinct line indexes among members. */
    @SerialName("lines_covered") val linesCovered: Int,
)

/** Response of `POST /api/nlp/rhyme-map`. */
@Serializable
data class RhymeMapResponse(
    /** Same model as pattern detect (words + grid line). */
    val lines: List<PatternLine>,
    val groups: List<MapGroup>,
    val match: MatchKind = MatchKind.RHYME,
    @SerialName("prefix_mode") val prefixMode: PrefixMode = PrefixMode.SOUND,
    @SerialName("elapsed_ms") val elapsedMs: Double,
)

/** The structured `detail.error` codes of the rhyme-map route (422). */
enum class RhymeMapErrorCode(val wire: String) {
    /** 0 or more than 16 lines, or no line with words. */
    RANGE_INVALID("map_range_invalid"),
    ;

    companion object {
        fun parse(code: String?): RhymeMapErrorCode? = entries.firstOrNull { it.wire == code }
    }
}
