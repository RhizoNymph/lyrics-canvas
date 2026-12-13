package dev.nymph.lyrics.app.editor.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectDragGesturesAfterLongPress
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInParent
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.unit.dp
import androidx.compose.ui.zIndex
import androidx.compose.runtime.rememberCoroutineScope
import dev.nymph.lyrics.app.editor.EditorUiState
import dev.nymph.lyrics.app.editor.score.DraftProblem
import dev.nymph.lyrics.app.editor.score.ScoreActions
import dev.nymph.lyrics.app.editor.score.ui.ScoreDraftSheetSlot
import dev.nymph.lyrics.app.editor.score.ui.ScoreModeBar
import dev.nymph.lyrics.app.editor.score.ui.StaffEditor
import kotlinx.coroutines.launch
import dev.nymph.lyrics.app.editor.GridEditorActions
import dev.nymph.lyrics.app.editor.RowSpan
import dev.nymph.lyrics.app.editor.SaveStatus
import dev.nymph.lyrics.app.editor.reorderTargetIndex
import dev.nymph.lyrics.app.editor.selectionIsAllRests
import dev.nymph.lyrics.logic.rhyme.map.CellMark

/**
 * The full-screen grid editor. Back clears the selection, then closes the active row's field,
 * then saves (the web editor's Escape / click-outside).
 */
@Composable
internal fun GridEditorScreen(
    state: EditorUiState,
    actions: GridEditorActions,
    onDiscard: () -> Unit,
    modifier: Modifier = Modifier,
    snackbar: SnackbarHostState = remember { SnackbarHostState() },
    topBarActions: @Composable RowScope.() -> Unit = {},
    /** Above the rows (the host's "Also on: …" line). */
    header: @Composable () -> Unit = {},
    bottomPanel: @Composable () -> Unit = {},
    /** The score layer (musical mode); null hides Make score / Grid / Staff. */
    scoreActions: ScoreActions? = null,
    /** "Make score"'s draft from a recording (the score tools' sheet); null offers only the local draft. */
    draftSheet: ScoreDraftSheetSlot? = null,
    onDraftProblemShown: () -> Unit = {},
    /** The rhyme map overlay; null leaves the rows plain. */
    mapOverlay: EditorMapOverlay? = null,
) {
    val scope = rememberCoroutineScope()
    val problem = state.draftProblem
    LaunchedEffect(problem) {
        if (problem != null) {
            onDraftProblemShown()
            snackbar.showSnackbar(
                when (problem) {
                    DraftProblem.NO_LYRICS -> "Add lyrics first: the score is made from the grid"
                    DraftProblem.TOO_LONG -> "The grid is too long for a score"
                },
            )
        }
    }
    val save = state.save
    LaunchedEffect(save) {
        if (save is SaveStatus.Failed) {
            snackbar.showSnackbar("Save failed: ${save.error.message}")
            actions.acknowledgeSaveError()
        }
    }
    BackHandler {
        when {
            state.staffShown && state.score.selected != null -> scoreActions?.selectSyllable(null)
            state.selection != null -> actions.clearSelection()
            mapOverlay?.open == true -> mapOverlay.onClose()
            state.rows.activeRow >= 0 -> actions.deactivateRow()
            else -> actions.save()
        }
    }
    Scaffold(
        modifier = modifier,
        topBar = {
            EditorTopBar(
                snippetType = state.snippetType,
                saving = state.isSaving,
                onSnippetTypeChange = actions::setSnippetType,
                onDiscard = onDiscard,
                onSave = actions::save,
                extraActions = topBarActions,
            )
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        Column(
            Modifier
                .fillMaxSize()
                .padding(padding)
                .consumeWindowInsets(padding)
                .imePadding(),
        ) {
            header()
            if (scoreActions != null) ScoreModeBar(state.staffScore != null, state.staffShown, scoreActions, draftSheet)
            val staff = state.staffScore
            if (scoreActions != null && state.staffShown && staff != null) {
                StaffEditor(
                    score = staff,
                    grid = state.rows.gridData,
                    selected = state.score.selected,
                    actions = scoreActions,
                    onMessage = { message -> scope.launch { snackbar.showSnackbar(message) } },
                    modifier = Modifier.weight(1f),
                )
                bottomPanel()
            } else {
                if (mapOverlay?.open == true) mapOverlay.strip()
                EditorRows(state, actions, Modifier.weight(1f), mapOverlay?.takeIf { it.open }?.marksFor)
                bottomPanel()
                HintBar(state)
            }
        }
    }
}

/** The rhyme map overlay as the editor screen shows it. */
internal class EditorMapOverlay(
    /** True while the overlay is on: its strip shows above the rows and back closes it. */
    val open: Boolean,
    /** The coloured cells of editor row `row`. */
    val marksFor: (row: Int) -> Map<Int, CellMark>,
    val strip: @Composable () -> Unit,
    val onClose: () -> Unit,
)

private enum class DropSide { ABOVE, BELOW }

@Composable
private fun EditorRows(
    state: EditorUiState,
    actions: GridEditorActions,
    modifier: Modifier = Modifier,
    mapMarks: ((row: Int) -> Map<Int, CellMark>)? = null,
) {
    val rows = state.rows
    val haptics = LocalHapticFeedback.current
    val spans = remember { mutableStateMapOf<Int, RowSpan>() }
    var dragFrom by remember { mutableStateOf<Int?>(null) }
    var dragDy by remember { mutableFloatStateOf(0f) }
    val lineCount = rows.lines.size
    val currentLineCount by rememberUpdatedState(lineCount)
    val currentActions by rememberUpdatedState(actions)
    val spanList = List(lineCount) { spans[it] }
    val target = dragFrom?.let { reorderTargetIndex(spanList, it, dragDy) }
    val indicator = MaterialTheme.colorScheme.primary
    val dragTint = MaterialTheme.colorScheme.surfaceVariant

    Column(modifier.fillMaxWidth().verticalScroll(rememberScrollState())) {
        rows.lines.forEachIndexed { row, text ->
            val sel = state.selection?.takeIf { it.row == row }
            val model = RowModel(
                index = row,
                text = text,
                line = state.rowLines.getOrNull(row),
                isActive = rows.activeRow == row,
                arranged = row in rows.arranged,
                caret = rows.caret?.takeIf { it.row == row },
                selection = sel,
                canRemoveRests = sel != null && selectionIsAllRests(state),
                canMoveUp = row > 0,
                canMoveDown = row < lineCount - 1,
                mapMarks = mapMarks?.invoke(row).orEmpty(),
            )
            val dragged = dragFrom == row
            val side = when {
                target == null || dragged || target != row -> null
                target < (dragFrom ?: row) -> DropSide.ABOVE
                else -> DropSide.BELOW
            }
            val bringIntoView = remember { BringIntoViewRequester() }
            LaunchedEffect(model.isActive) { if (model.isActive) bringIntoView.bringIntoView() }
            EditorRow(
                model = model,
                extendMode = state.extendMode,
                actions = actions,
                handleModifier = Modifier.pointerInput(row) {
                    detectDragGesturesAfterLongPress(
                        onDragStart = {
                            haptics.performHapticFeedback(HapticFeedbackType.LongPress)
                            dragFrom = row
                            dragDy = 0f
                        },
                        onDrag = { change, amount ->
                            change.consume()
                            dragDy += amount.y
                        },
                        onDragEnd = {
                            val to = reorderTargetIndex(List(currentLineCount) { spans[it] }, row, dragDy)
                            dragFrom = null
                            dragDy = 0f
                            currentActions.reorderRow(row, to)
                        },
                        onDragCancel = {
                            dragFrom = null
                            dragDy = 0f
                        },
                    )
                },
                modifier = Modifier
                    .onGloballyPositioned { c ->
                        val top = c.positionInParent().y
                        spans[row] = RowSpan(top, top + c.size.height)
                    }
                    .bringIntoViewRequester(bringIntoView)
                    .zIndex(if (dragged) 1f else 0f)
                    .graphicsLayer { translationY = if (dragged) dragDy else 0f }
                    .then(if (dragged) Modifier.background(dragTint) else Modifier)
                    .drawWithContent {
                        drawContent()
                        if (side != null) {
                            val y = if (side == DropSide.ABOVE) 0f else size.height
                            drawLine(indicator, Offset(0f, y), Offset(size.width, y), strokeWidth = 3.dp.toPx())
                        }
                    },
            )
        }
        TextButton(onClick = { actions.insertRowAfter(lineCount - 1) }, modifier = Modifier.padding(start = 8.dp)) {
            Text("+ Add line")
        }
    }
}

@Composable
private fun HintBar(state: EditorUiState) {
    val hint = if (state.selection != null) {
        "Long-press the chunk and drag to move · drag the dots to extend · +· rest · − remove rests"
    } else {
        "Tap a syllable to select · tap a line number to edit · long-press ≡ to move a line"
    }
    val colors = MaterialTheme.colorScheme
    Column(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
        state.syllabifyError?.let {
            Text(
                "Syllables are local estimates (syllabify failed: ${it.message})",
                style = MaterialTheme.typography.labelSmall,
                color = colors.error,
            )
        }
        Text(hint, style = MaterialTheme.typography.labelSmall, color = colors.onSurfaceVariant)
    }
}
