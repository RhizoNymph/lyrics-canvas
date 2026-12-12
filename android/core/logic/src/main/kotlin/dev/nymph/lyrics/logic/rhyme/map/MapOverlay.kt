package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MapGroup
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.RhymeMapRequest
import dev.nymph.lyrics.model.RhymeMapResponse

/** Where the current map request stands. */
sealed interface MapStatus {
    /** A request is in flight; [previous] is the map still shown (an edit re-run), null after a range or option change. */
    data class Loading(val previous: RhymeMapResponse?) : MapStatus

    data class Ready(val response: RhymeMapResponse) : MapStatus

    /** Offline: the map needs the server; nothing was sent. */
    data object Unavailable : MapStatus

    data class Failed(val error: MapError) : MapStatus
}

/** The answer to request number `generation`. */
sealed interface MapAnswer {
    data class Map(val response: RhymeMapResponse) : MapAnswer

    data class Failure(val failure: MapFailure) : MapAnswer
}

/**
 * The editor's rhyme-map overlay (docs/features/android_rhyme_map.md). Built only by [reduceMap].
 *
 * Invariant: [generation] only grows; every change that needs a new request bumps it, and an
 * answer carrying an older generation is dropped. [options] survive closing.
 */
sealed interface MapOverlayState {
    val generation: Int
    val options: MapOptions

    data class Closed(override val generation: Int = 0, override val options: MapOptions = MapOptions()) : MapOverlayState

    data class Open(
        val target: MapTarget,
        val range: MapRange,
        override val options: MapOptions,
        val status: MapStatus,
        override val generation: Int,
        /** The chip tapped last (its group highlighted, its members listed); null = none. */
        val focused: String? = null,
        /** What the last "Use as slot" said. */
        val notice: SlotNotice? = null,
    ) : MapOverlayState {
        /** The map to colour: the answer, or the one kept while an edit re-run loads. */
        val response: RhymeMapResponse?
            get() = when (status) {
                is MapStatus.Ready -> status.response
                is MapStatus.Loading -> status.previous
                else -> null
            }

        val loading: Boolean get() = status is MapStatus.Loading

        val request: RhymeMapRequest get() = mapRequest(target, range, options)

        val focusedGroup: MapGroup? get() = focused?.let { id -> response?.groups?.firstOrNull { it.id == id } }
    }
}

sealed interface MapEvent {
    /** "Rhymes in these lines": open on [range] (or move an open overlay there). */
    data class Show(val target: MapTarget, val range: MapRange) : MapEvent

    /** Back or the close button. */
    data object Close : MapEvent

    data class SetMatch(val match: MatchKind) : MapEvent

    data class SetPrefixMode(val mode: PrefixMode) : MapEvent

    data class SetStrength(val strength: MapStrength) : MapEvent

    /** The strip's line steppers. */
    data class SetRange(val range: MapRange) : MapEvent

    /** The text changed (already debounced): re-run on the grid lines now there. */
    data class Edited(val lines: List<GridLine>) : MapEvent

    data class Answered(val generation: Int, val answer: MapAnswer) : MapEvent

    /** A group chip tapped: highlight it (tap again to clear). */
    data class Focus(val groupId: String) : MapEvent

    data class Notice(val notice: SlotNotice?) : MapEvent
}

/** The overlay after [event]; pure. */
fun reduceMap(state: MapOverlayState, event: MapEvent): MapOverlayState = when (event) {
    is MapEvent.Show -> {
        val open = state as? MapOverlayState.Open
        if (open != null && open.target == event.target && open.range == event.range && open.status !is MapStatus.Failed && open.status != MapStatus.Unavailable) {
            open
        } else {
            MapOverlayState.Open(event.target, event.range, state.options, MapStatus.Loading(null), state.generation + 1)
        }
    }
    MapEvent.Close -> if (state is MapOverlayState.Open) MapOverlayState.Closed(state.generation, state.options) else state
    is MapEvent.SetMatch -> withOptions(state, state.options.copy(match = event.match))
    is MapEvent.SetPrefixMode -> withOptions(state, state.options.copy(prefixMode = event.mode))
    is MapEvent.SetStrength -> withOptions(state, state.options.copy(strength = event.strength))
    is MapEvent.SetRange -> when (state) {
        is MapOverlayState.Open -> if (state.range == event.range) state else rerun(state.copy(range = event.range), keepMap = false)
        is MapOverlayState.Closed -> state
    }
    is MapEvent.Edited -> when (state) {
        is MapOverlayState.Open -> when (val range = state.range.clampedTo(event.lines)) {
            null -> MapOverlayState.Closed(state.generation, state.options)
            else -> rerun(state.copy(range = range), keepMap = true)
        }
        is MapOverlayState.Closed -> state
    }
    is MapEvent.Answered -> answered(state, event)
    is MapEvent.Focus -> when (state) {
        is MapOverlayState.Open -> when {
            state.focused == event.groupId -> state.copy(focused = null)
            state.response?.groups?.any { it.id == event.groupId } == true -> state.copy(focused = event.groupId, notice = null)
            else -> state
        }
        is MapOverlayState.Closed -> state
    }
    is MapEvent.Notice -> if (state is MapOverlayState.Open) state.copy(notice = event.notice) else state
}

private fun withOptions(state: MapOverlayState, options: MapOptions): MapOverlayState = when {
    options == state.options -> state
    state is MapOverlayState.Open -> rerun(state.copy(options = options), keepMap = false)
    state is MapOverlayState.Closed -> state.copy(options = options)
    else -> state
}

/** A new request: the generation moves on; [keepMap] keeps the shown map while it loads (edit re-runs). */
private fun rerun(state: MapOverlayState.Open, keepMap: Boolean): MapOverlayState.Open = state.copy(
    status = MapStatus.Loading(if (keepMap) state.response else null),
    generation = state.generation + 1,
    focused = if (keepMap) state.focused else null,
    notice = null,
)

private fun answered(state: MapOverlayState, event: MapEvent.Answered): MapOverlayState {
    if (state !is MapOverlayState.Open || event.generation != state.generation) return state
    return when (val answer = event.answer) {
        is MapAnswer.Map -> {
            val before = state.focusedGroup
            val kept = before?.let { old -> answer.response.groups.firstOrNull { it.id == old.id && it.label == old.label }?.id }
            state.copy(status = MapStatus.Ready(answer.response), focused = kept)
        }
        is MapAnswer.Failure -> when (val failure = answer.failure) {
            MapFailure.Unavailable -> state.copy(status = MapStatus.Unavailable, focused = null)
            is MapFailure.Failed -> state.copy(status = MapStatus.Failed(failure.error), focused = null)
        }
    }
}
