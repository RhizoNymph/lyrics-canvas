package dev.nymph.lyrics.logic.rhyme.pattern

import dev.nymph.lyrics.logic.wordbank.WordTextCheck
import dev.nymph.lyrics.logic.wordbank.validateWordText
import dev.nymph.lyrics.model.PatternSet
import dev.nymph.lyrics.model.PatternSuggestResponse

/**
 * Ranked sets (docs/features/rhyme_map.md, "Ranked sets"): one pick per slot, ranked by the server.
 * The Sets list shows them above the slot columns; a tap puts a whole set in the tuple tray.
 */

/** Sets that use none of the dismissed (or materialized) candidates. */
fun visibleSets(sets: List<PatternSet>, dismissed: Set<String>): List<PatternSet> =
    if (dismissed.isEmpty()) sets else sets.filter { set -> set.picks.none { it.candidate.id in dismissed } }

/** The sets of a first-page answer, dismissed picks hidden. */
fun firstPageSets(response: PatternSuggestResponse, dismissed: Set<String>): List<PatternSet> = visibleSets(response.sets, dismissed)

/** A tap on a set: the tray holds exactly its picks (for the slots in [order]; others are left out). */
fun trayFromSet(set: PatternSet, order: List<SlotId>): TupleTray {
    val on = order.toSet()
    val picks = set.picks
        .map { SlotId(it.slotId) to TuplePick(it.candidate.id, it.candidate.text) }
        .filter { (slot, _) -> slot in on }
        .toMap()
    return TupleTray(picks)
}

/** The tray holds exactly [set] (the row shows as applied). */
fun setInTray(tray: TupleTray, set: PatternSet, order: List<SlotId>): Boolean =
    !tray.isEmpty && tray == trayFromSet(set, order)

/** The picks' texts in slot order. */
fun setTexts(set: PatternSet): List<String> = set.picks.map { it.candidate.text }

/** "+ bank" on a set: its texts that are valid word bank entries, without repeats (case-insensitive). */
fun setBankWords(set: PatternSet): List<String> =
    setTexts(set).filter { validateWordText(it) is WordTextCheck.Valid }.distinctBy { it.lowercase() }
