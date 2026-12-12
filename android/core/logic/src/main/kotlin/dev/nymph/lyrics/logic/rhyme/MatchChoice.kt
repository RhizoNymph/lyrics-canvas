package dev.nymph.lyrics.logic.rhyme

import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode

/**
 * The Rhyme | Prefix switch with its Sound | Spelling sub-toggle (docs/features/rhyme_map.md,
 * "Prefix and sets UI"). A prefix mode exists only with prefix, so "rhyme by spelling" cannot be
 * represented. The spelling letter count is always the server default (3).
 */
sealed interface MatchChoice {
    val kind: MatchKind

    data object Rhyme : MatchChoice {
        override val kind: MatchKind get() = MatchKind.RHYME
    }

    data class Prefix(val mode: PrefixMode = PrefixMode.SOUND) : MatchChoice {
        override val kind: MatchKind get() = MatchKind.PREFIX
    }

    companion object {
        val DEFAULT: MatchChoice = Rhyme
    }
}

val MatchChoice.isPrefix: Boolean get() = this is MatchChoice.Prefix

/** The prefix mode, or null for rhyme. */
val MatchChoice.prefixMode: PrefixMode? get() = (this as? MatchChoice.Prefix)?.mode

/** The switch: rhyme, or prefix in [lastMode] (a prefix choice keeps its own mode). */
fun MatchChoice.withKind(kind: MatchKind, lastMode: PrefixMode = PrefixMode.SOUND): MatchChoice = when (kind) {
    MatchKind.RHYME -> MatchChoice.Rhyme
    MatchKind.PREFIX -> this as? MatchChoice.Prefix ?: MatchChoice.Prefix(lastMode)
}

/** The sub-toggle: changes a prefix choice's mode; rhyme stays rhyme. */
fun MatchChoice.withMode(mode: PrefixMode): MatchChoice = when (this) {
    MatchChoice.Rhyme -> this
    is MatchChoice.Prefix -> copy(mode = mode)
}

/** The request's match fields, each null (omitted) when it holds the server default. */
data class MatchFields(val match: MatchKind?, val prefixMode: PrefixMode?)

fun MatchChoice.requestFields(): MatchFields = when (this) {
    MatchChoice.Rhyme -> MatchFields(null, null)
    is MatchChoice.Prefix -> MatchFields(MatchKind.PREFIX, mode.requestValue)
}

/** The stored form (DataStore): `rhyme`, `prefix:sound` or `prefix:spelling`. */
val MatchChoice.stored: String
    get() = when (this) {
        MatchChoice.Rhyme -> "rhyme"
        is MatchChoice.Prefix -> when (mode) {
            PrefixMode.SOUND -> "prefix:sound"
            PrefixMode.SPELLING -> "prefix:spelling"
        }
    }

/** Reads [stored]; anything else (nothing saved, an unknown value) is rhyme. */
fun parseMatchChoice(saved: String?): MatchChoice = when (saved) {
    "prefix:sound" -> MatchChoice.Prefix(PrefixMode.SOUND)
    "prefix:spelling" -> MatchChoice.Prefix(PrefixMode.SPELLING)
    else -> MatchChoice.Rhyme
}

val MatchKind.label: String
    get() = when (this) {
        MatchKind.RHYME -> "Rhyme"
        MatchKind.PREFIX -> "Prefix"
    }

val PrefixMode.label: String
    get() = when (this) {
        PrefixMode.SOUND -> "Sound"
        PrefixMode.SPELLING -> "Spelling"
    }

const val RHYMES_WITH_TITLE: String = "Rhymes with"
const val SHARES_PREFIX_TITLE: String = "Shares a prefix with"

/** The word bank's rhymes-with view title. */
fun bankMatchTitle(choice: MatchChoice): String = if (choice.isPrefix) SHARES_PREFIX_TITLE else RHYMES_WITH_TITLE

/** The sheet's k label: rhymes count trailing syllables, prefixes leading ones. */
fun depthLabel(choice: MatchChoice): String = if (choice.isPrefix) "k (leading syllables)" else "k (rhyming syllables)"

/** A candidate's text split for the spelling highlight: [head] holds the shared leading letters. */
data class PrefixHighlight(val head: String, val tail: String)

/**
 * Splits [text] after its first [prefixLetters] letters (Unicode letters, counted by code point;
 * apostrophes, hyphens and spaces in between are kept in the head but not counted, as the server's
 * `spelling_letters` drops them). Null without a positive count or with an empty text; a text with
 * fewer letters is all head.
 */
fun prefixHighlight(text: String, prefixLetters: Int?): PrefixHighlight? {
    if (prefixLetters == null || prefixLetters <= 0 || text.isEmpty()) return null
    var letters = 0
    var i = 0
    while (i < text.length) {
        val cp = text.codePointAt(i)
        i += Character.charCount(cp)
        if (Character.isLetter(cp)) {
            letters++
            if (letters == prefixLetters) return PrefixHighlight(text.substring(0, i), text.substring(i))
        }
    }
    return PrefixHighlight(text, "")
}
