package dev.nymph.lyrics.app.editor.map

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dev.nymph.lyrics.data.repository.RhymeMapRepository
import dev.nymph.lyrics.logic.rhyme.map.MapAnswer
import dev.nymph.lyrics.logic.rhyme.map.MapEdge
import dev.nymph.lyrics.logic.rhyme.map.MapEvent
import dev.nymph.lyrics.logic.rhyme.map.MapOverlayState
import dev.nymph.lyrics.logic.rhyme.map.MapRange
import dev.nymph.lyrics.logic.rhyme.map.MapRangeCheck
import dev.nymph.lyrics.logic.rhyme.map.MapRangeProblem
import dev.nymph.lyrics.logic.rhyme.map.MapStrength
import dev.nymph.lyrics.logic.rhyme.map.MapTarget
import dev.nymph.lyrics.logic.rhyme.map.SlotNotice
import dev.nymph.lyrics.logic.rhyme.map.UseAsSlotPlan
import dev.nymph.lyrics.logic.rhyme.map.mapRangeForRows
import dev.nymph.lyrics.logic.rhyme.map.moved
import dev.nymph.lyrics.logic.rhyme.map.planUseAsSlot
import dev.nymph.lyrics.logic.rhyme.map.reduceMap
import dev.nymph.lyrics.logic.rhyme.map.saveFailure
import dev.nymph.lyrics.logic.rhyme.map.toMapFailure
import dev.nymph.lyrics.logic.rhyme.pattern.SlotBoard
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.model.Snippet
import dev.nymph.lyrics.model.error.ApiResult
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch

/** Edits re-run an open map this long after the last change. */
const val MAP_RERUN_DEBOUNCE_MS: Long = 600

/** One-shot work for the editor host. */
sealed interface MapEffect {
    /** The editor's pending edits were saved before mapping: hand the snippet to the canvas. */
    data class Saved(val snippet: Snippet) : MapEffect

    /** Open the rhyme sheet in pattern mode on the map's lines (2+ lines). */
    data class OpenPattern(val range: MapRange) : MapEffect
}

/**
 * The editor's rhyme-map overlay (docs/features/android_rhyme_map.md). State is the pure
 * [reduceMap] reducer's; this class runs its requests. The server maps the *saved* snippet, so
 * every request first saves the editor's pending edits through [flush] (no request when nothing
 * changed). A newer request cancels an older one, and [MapEvent.Answered] drops a stale answer by
 * generation. Edits re-run an open map [debounceMs] after the last one. Never throws.
 */
@OptIn(FlowPreview::class)
class RhymeMapViewModel(
    private val target: MapTarget,
    private val repo: RhymeMapRepository,
    private val flush: suspend () -> ApiResult<Snippet>,
    private val debounceMs: Long = MAP_RERUN_DEBOUNCE_MS,
) : ViewModel() {
    private val ui = MutableStateFlow<MapOverlayState>(MapOverlayState.Closed())
    val state: StateFlow<MapOverlayState> = ui.asStateFlow()

    private val effectChannel = Channel<MapEffect>(Channel.BUFFERED)
    val effects: Flow<MapEffect> = effectChannel.receiveAsFlow()

    private val edits = Channel<List<GridLine>>(Channel.CONFLATED)
    private var job: Job? = null
    private var lastSaved: Snippet? = null

    /** The grid lines the current map was asked for; an edit report with the same lines is no edit. */
    private var mappedLines: List<GridLine>? = null

    init {
        viewModelScope.launch {
            edits.receiveAsFlow().debounce(debounceMs).collect { lines ->
                if (ui.value is MapOverlayState.Open && lines != mappedLines) {
                    mappedLines = lines
                    dispatch(MapEvent.Edited(lines))
                }
            }
        }
    }

    /**
     * "Rhymes in these lines" on editor rows `firstRow..lastRow` (a partial selection counts its
     * whole rows). [rowLines] is the grid line of every row (null for blank rows). The problem, when
     * the rows cannot be mapped, for the host to show; the overlay is unchanged then.
     */
    fun openRows(rowLines: List<GridLine?>, firstRow: Int, lastRow: Int): MapRangeProblem? =
        when (val check = mapRangeForRows(rowLines, firstRow, lastRow)) {
            is MapRangeCheck.Invalid -> check.problem
            is MapRangeCheck.Ok -> {
                mappedLines = rowLines.filterNotNull()
                dispatch(MapEvent.Show(target, check.range), openPattern = true)
                null
            }
        }

    /** The strip's line steppers. */
    fun moveEdge(edge: MapEdge, delta: Int, lines: List<GridLine>): MapRangeProblem? {
        val open = ui.value as? MapOverlayState.Open ?: return null
        return when (val check = open.range.moved(edge, delta, lines)) {
            is MapRangeCheck.Invalid -> check.problem
            is MapRangeCheck.Ok -> {
                mappedLines = lines
                dispatch(MapEvent.SetRange(check.range), openPattern = true)
                null
            }
        }
    }

    /** Back or the close button. */
    fun close() {
        job?.cancel()
        dispatch(MapEvent.Close)
    }

    fun setMatch(match: MatchKind) = dispatch(MapEvent.SetMatch(match))

    fun setPrefixMode(mode: PrefixMode) = dispatch(MapEvent.SetPrefixMode(mode))

    fun setStrength(strength: MapStrength) = dispatch(MapEvent.SetStrength(strength))

    /** A group chip tapped (again to clear). */
    fun focus(groupId: String) = dispatch(MapEvent.Focus(groupId))

    /** The editor's grid changed; while open, the map re-runs [debounceMs] after the last change. */
    fun edited(lines: List<GridLine>) {
        if (ui.value is MapOverlayState.Open) edits.trySend(lines)
    }

    /**
     * "Use as slot" on group [groupId] against the pattern's [board] (null when the pattern is not
     * ready for this snippet). The edit for the pattern's slot reducer when it is accepted, else null;
     * either way the strip's notice says what happened.
     */
    fun useAsSlot(groupId: String, board: SlotBoard?): SlotEdit? {
        val open = ui.value as? MapOverlayState.Open ?: return null
        val group = open.response?.groups?.firstOrNull { it.id == groupId } ?: return null
        return when (val plan = planUseAsSlot(group, board)) {
            is UseAsSlotPlan.Apply -> {
                dispatch(MapEvent.Notice(SlotNotice.Added(plan.letter)))
                plan.edit
            }
            is UseAsSlotPlan.Blocked -> {
                dispatch(MapEvent.Notice(plan.notice))
                null
            }
        }
    }

    private fun dispatch(event: MapEvent, openPattern: Boolean = false) {
        val before = ui.value
        val after = reduceMap(before, event)
        ui.value = after
        if (after is MapOverlayState.Open && after.generation != before.generation) fetch(after, openPattern)
    }

    private fun fetch(open: MapOverlayState.Open, openPattern: Boolean) {
        job?.cancel()
        job = viewModelScope.launch {
            val answer = when (val saved = flush()) {
                is ApiResult.Failure -> MapAnswer.Failure(saveFailure(saved.error))
                is ApiResult.Success -> {
                    if (saved.value != lastSaved) {
                        lastSaved = saved.value
                        effectChannel.send(MapEffect.Saved(saved.value))
                    }
                    if (openPattern && open.range.size >= 2) effectChannel.send(MapEffect.OpenPattern(open.range))
                    when (val result = repo.map(open.request)) {
                        is ApiResult.Success -> MapAnswer.Map(result.value)
                        is ApiResult.Failure -> MapAnswer.Failure(toMapFailure(result.error))
                    }
                }
            }
            dispatch(MapEvent.Answered(open.generation, answer))
        }
    }
}
