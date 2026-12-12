package dev.nymph.lyrics.app.rhyme

import dev.nymph.lyrics.logic.rhyme.BandedItem
import dev.nymph.lyrics.logic.rhyme.ManualSlotError
import dev.nymph.lyrics.logic.rhyme.OrderPresentation
import dev.nymph.lyrics.logic.rhyme.ResultOrdering
import dev.nymph.lyrics.logic.rhyme.rowBand
import dev.nymph.lyrics.logic.rhyme.withBandHeaders
import dev.nymph.lyrics.logic.rhyme.ManualSlotResult
import dev.nymph.lyrics.logic.rhyme.RhymeError
import dev.nymph.lyrics.logic.rhyme.RhymeQueryParams
import dev.nymph.lyrics.logic.rhyme.ShownRange
import dev.nymph.lyrics.logic.rhyme.SlotMode
import dev.nymph.lyrics.logic.rhyme.isPrefix
import dev.nymph.lyrics.logic.rhyme.listRows
import dev.nymph.lyrics.logic.rhyme.parseManualSlot
import dev.nymph.lyrics.logic.rhyme.rhythmFitEligible
import dev.nymph.lyrics.logic.rhyme.rhythmNote as rhythmNoteOf
import dev.nymph.lyrics.logic.tags.ExpressionField
import dev.nymph.lyrics.logic.tags.RhymeTagFilter
import dev.nymph.lyrics.logic.tags.rhymeTagFilter
import dev.nymph.lyrics.model.AnchorRange
import dev.nymph.lyrics.model.Provenance
import dev.nymph.lyrics.model.RhymeCandidate
import dev.nymph.lyrics.model.RhymeUnit
import dev.nymph.lyrics.model.Slot
import dev.nymph.lyrics.model.SnippetId
import dev.nymph.lyrics.logic.rhyme.canLoadMore as canLoadMoreRows
import dev.nymph.lyrics.logic.rhyme.shownRange as shownRows

/** The inputs a rhyme query depends on (besides the canvas selection). */
data class RhymeControls(
    val typedText: String,
    val params: RhymeQueryParams,
    val excluded: Set<SnippetId>,
    val ranges: Map<SnippetId, AnchorRange>,
    /** "Only my lines matching": restricts the notes source. */
    val tagFilter: ExpressionField,
)

/** The rhyme sheet session (rhymeStore.ts). Results never reach the canvas until materialized. */
data class RhymeUiState(
    val open: Boolean = false,
    val typedText: String = "",
    val params: RhymeQueryParams = RhymeQueryParams(),
    /** Raw manual-slot inputs; [params] holds the parsed slot when valid. */
    val manualCount: String = "",
    val manualStress: String = "",
    /** Chips removed from this query. */
    val excluded: Set<SnippetId> = emptySet(),
    /** Word ranges picked on chips. */
    val ranges: Map<SnippetId, AnchorRange> = emptyMap(),
    /** Chips whose next word tap closes the range. */
    val awaitingEnd: Set<SnippetId> = emptySet(),
    val expandedChips: Set<SnippetId> = emptySet(),
    /** Anchor units echoed by the server. */
    val anchors: List<RhymeUnit> = emptyList(),
    val candidates: List<RhymeCandidate> = emptyList(),
    val total: Int = 0,
    val offset: Int = 0,
    /** Dismissed or materialized candidate ids; sent as `exclude_ids`. */
    val dismissed: Set<String> = emptySet(),
    /** Materializations per anchor snippet this session (row step-down). */
    val materializeCounts: Map<SnippetId, Int> = emptyMap(),
    /** The slot sent with the last query. */
    val slot: Slot? = null,
    val loading: Boolean = false,
    val error: RhymeError? = null,
    val expandedRow: String? = null,
    /** Candidates whose materialize request is in flight. */
    val materializing: Set<String> = emptySet(),
    /** The canvas as last seen: selection and snippets are current, the camera may be stale (read it from the port). */
    val canvas: RhymeCanvasView? = null,
    /** "Only my lines matching" (kept when the sheet closes, like the other query controls). */
    val tagFilter: ExpressionField = ExpressionField(),
    /** The order the shown candidates were fetched with (asked, and applied by the server). */
    val ordering: ResultOrdering = ResultOrdering(),
) {
    val controls: RhymeControls get() = RhymeControls(typedText, params, excluded, ranges, tagFilter)

    /** The filter is known-invalid while the notes source is on, so no query is sent. */
    val tagFilterBlocked: Boolean get() = rhymeTagFilter(tagFilter, params.sources.notes) is RhymeTagFilter.Blocked

    val chips: List<AnchorChip> get() = anchorChips(canvas, excluded, ranges, anchors, expandedChips, awaitingEnd)

    val rows: List<RhymeCandidate> get() = listRows(candidates, offset, dismissed)

    /** Headers or not, and the "Meaning order unavailable" note. */
    val presentation: OrderPresentation get() = ordering.presentation

    /** [rows] with band headers where the band changes, when meaning order was applied. */
    val items: List<BandedItem<RhymeCandidate>> get() = withBandHeaders(rows, presentation) { rowBand(it.band, it.score) }

    val shown: ShownRange get() = shownRows(rows.size, total)

    val canLoadMore: Boolean get() = canLoadMoreRows(loading, offset, total)

    /** "Fit rhythm" is offered only for rhymes, while a snippet chip anchors the query. */
    val rhythmToggleShown: Boolean
        get() = !params.match.isPrefix && canvas?.let { rhythmFitEligible(it.selectedIds, it.selectedSnippets, excluded) } == true

    /** Why rhythm fit was asked for and not applied to the shown rows; null otherwise. */
    val rhythmNote: String? get() = rhythmNoteOf(ordering.rhythm)

    /** The typed phrase's echoed rhyme key. */
    val typedKey: String? get() = anchors.firstOrNull { it.provenance == Provenance.GENERATED }?.rhymeKey?.joinToString(" ")

    /** Why the manual slot inputs are invalid; null when valid, empty, or not in manual mode. */
    val manualError: ManualSlotError?
        get() {
            if (params.slotMode != SlotMode.MANUAL || (manualCount.isEmpty() && manualStress.isEmpty())) return null
            return (parseManualSlot(manualCount, manualStress) as? ManualSlotResult.Invalid)?.reason
        }

    /** The parsed manual slot, or null when blank or invalid. */
    fun manualSlot(): Slot? = if (manualCount.isEmpty() && manualStress.isEmpty()) {
        null
    } else {
        (parseManualSlot(manualCount, manualStress) as? ManualSlotResult.Ok)?.slot
    }
}
