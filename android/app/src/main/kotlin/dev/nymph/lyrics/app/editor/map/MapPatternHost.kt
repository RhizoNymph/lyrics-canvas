package dev.nymph.lyrics.app.editor.map

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import dev.nymph.lyrics.app.rhyme.pattern.PatternSeed
import dev.nymph.lyrics.app.rhyme.pattern.PatternViewModel
import dev.nymph.lyrics.logic.rhyme.map.MapRange
import dev.nymph.lyrics.logic.rhyme.pattern.RangeProblem
import dev.nymph.lyrics.logic.rhyme.pattern.SlotBoard
import dev.nymph.lyrics.logic.rhyme.pattern.SlotEdit
import dev.nymph.lyrics.model.SnippetId

/** The rhyme sheet's pattern mode as the editor's rhyme map uses it. */
interface MapPatternHost {
    /** The pattern's board when pattern mode is detected on [snippetId]; null otherwise. */
    fun board(snippetId: SnippetId): SlotBoard?

    /** Open the rhyme sheet in pattern mode on grid lines [range] of [snippetId]; the problem when it cannot. */
    fun openPattern(snippetId: SnippetId, range: MapRange): RangeProblem?

    /** Add a slot through the pattern's slot reducer (pre-checked by the map) and show the sheet. */
    fun addSlot(edit: SlotEdit)

    /** The map closed or the editor left: end the pattern session the map started and hide the sheet. */
    fun release()
}

/**
 * [MapPatternHost] over the canvas entry's [PatternViewModel] (shared with the canvas screen), with
 * the editor's own sheet visibility. [seed] gives the rhyme sheet's controls a session starts from.
 */
class PatternSheetHost(private val pattern: PatternViewModel, private val seed: () -> PatternSeed) : MapPatternHost {
    /** True while the editor shows the rhyme sheet. */
    var sheetOpen: Boolean by mutableStateOf(false)
        private set

    /** True once the map started a pattern session (so [release] only ends ours). */
    private var started = false

    override fun board(snippetId: SnippetId): SlotBoard? =
        pattern.state.value.session?.takeIf { it.target.snippetId == snippetId }?.board

    override fun openPattern(snippetId: SnippetId, range: MapRange): RangeProblem? {
        val problem = pattern.enterRange(snippetId, range.start, range.end, seed())
        if (problem == null) {
            started = true
            sheetOpen = true
        }
        return problem
    }

    override fun addSlot(edit: SlotEdit) {
        pattern.edit(edit)
        sheetOpen = true
    }

    /** The sheet was dismissed; the session stays so "Use as slot" still works. */
    fun hideSheet() {
        sheetOpen = false
    }

    override fun release() {
        sheetOpen = false
        if (started) pattern.exit()
        started = false
    }
}
