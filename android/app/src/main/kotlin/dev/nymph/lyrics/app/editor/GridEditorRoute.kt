package dev.nymph.lyrics.app.editor

import dev.nymph.lyrics.app.sync.NeedsConnectionButton
import androidx.compose.foundation.layout.RowScope
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.TextButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import dev.nymph.lyrics.app.di.AppContainer
import dev.nymph.lyrics.app.editor.ui.AlsoOnLine
import dev.nymph.lyrics.app.editor.ui.GridEditorScreen
import dev.nymph.lyrics.app.editor.map.MapEffect
import dev.nymph.lyrics.app.editor.map.MapPatternHost
import dev.nymph.lyrics.app.editor.map.RhymeMapViewModel
import dev.nymph.lyrics.app.editor.map.mapRangeProblemText
import dev.nymph.lyrics.app.editor.map.ui.MapControlStrip
import dev.nymph.lyrics.app.editor.map.ui.MapStripActions
import dev.nymph.lyrics.app.editor.ui.EditorMapOverlay
import dev.nymph.lyrics.app.editor.ui.LocalAddToWordBank
import dev.nymph.lyrics.app.editor.ui.LocalRhymesInLines
import dev.nymph.lyrics.app.rhyme.pattern.rangeProblemText
import dev.nymph.lyrics.logic.rhyme.map.MapEdge
import dev.nymph.lyrics.logic.rhyme.map.MapOverlayState
import dev.nymph.lyrics.logic.rhyme.map.MapStrength
import dev.nymph.lyrics.logic.rhyme.map.MapTarget
import dev.nymph.lyrics.logic.rhyme.map.mapRowMarks
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode
import dev.nymph.lyrics.app.score.tools.ScoreDraftSheet
import dev.nymph.lyrics.app.score.tools.ScoreExportMenu
import dev.nymph.lyrics.app.ui.userMessage
import dev.nymph.lyrics.app.voice.recordings.RecordingsSection
import dev.nymph.lyrics.app.voice.recordings.RecordingsViewModel
import dev.nymph.lyrics.app.voice.ui.VoiceCaptureHost
import dev.nymph.lyrics.app.voice.ui.voiceCaptureViewModel
import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.Snippet
import dev.nymph.lyrics.model.error.ApiResult
import dev.nymph.lyrics.model.voice.RecordingId
import dev.nymph.lyrics.model.voice.VoiceTakeTarget
import kotlinx.coroutines.launch
import java.util.UUID

/**
 * Entry point of the full-screen grid editor. The canvas screen navigates here with the snippet
 * to edit and receives the saved snippet through [onSaved] (or nothing via [onClose], which is
 * also Discard). This signature is the contract between the canvas and editor workstreams.
 *
 * Voice takes: Record saves pending edits first, then opens the recording modal targeting this
 * snippet (append); the returned snippet replaces the editor rows and reaches the canvas through
 * [onSnippetChanged] without closing the editor. The recordings section lists its takes.
 */
@Composable
fun GridEditorRoute(
    container: AppContainer,
    snippet: Snippet,
    onSaved: (Snippet) -> Unit,
    onClose: () -> Unit,
    modifier: Modifier = Modifier,
    onSnippetChanged: (Snippet) -> Unit = {},
    /** More top-bar actions from the host (the tag picker's "Tags"). */
    extraTopBarActions: @Composable RowScope.() -> Unit = {},
    /** "Add to word bank" on a line field's text selection; null hides it. */
    onAddToWordBank: ((String) -> Unit)? = null,
    /** A recording's "Check transcript" (the host navigates to the check screen). */
    onCheckTranscript: (RecordingId) -> Unit = {},
    /** Opens another canvas from the "Also on: …" line; null leaves the names as plain text. */
    onOpenCanvas: ((CanvasId) -> Unit)? = null,
    /** The rhyme sheet's pattern mode for the rhyme map (2+ lines, "Use as slot"); null maps without it. */
    patternHost: MapPatternHost? = null,
) {
    // One ViewModel per visit: survives rotation (saveable key), fresh when the editor is reopened,
    // even if the host keeps one ViewModelStore across visits.
    val visit = rememberSaveable { UUID.randomUUID().toString() }
    val viewModel = viewModel(key = "grid-editor-${snippet.id.value}-$visit") {
        GridEditorViewModel(snippet, container.nlp, container.snippets)
    }
    val voice = voiceCaptureViewModel(container, snippet.canvasId, key = "voice-editor-${snippet.id.value}-$visit")
    val recordings = viewModel(key = "recordings-${snippet.id.value}-$visit") {
        RecordingsViewModel(
            snippet.id,
            container.voice,
            container.recordingsCacheDir,
            container.newAudioPlayer(),
            container.recordingUpdates.updates,
        )
    }
    val mapVm = viewModel(key = "rhyme-map-${snippet.id.value}-$visit") {
        RhymeMapViewModel(MapTarget(snippet.canvasId, snippet.id), container.rhymeMap, flush = viewModel::flushPendingEdits)
    }
    val state by viewModel.state.collectAsStateWithLifecycle()
    val mapState by mapVm.state.collectAsStateWithLifecycle()
    val recordingsState by recordings.state.collectAsStateWithLifecycle()
    val currentOnSaved by rememberUpdatedState(onSaved)
    val currentOnChanged by rememberUpdatedState(onSnippetChanged)
    val snackbar = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    var flushing by remember { mutableStateOf(false) }

    val save = state.save
    LaunchedEffect(save) {
        if (save is SaveStatus.Saved) currentOnSaved(save.snippet)
    }
    LaunchedEffect(voice) {
        voice.saved.collect { saved ->
            viewModel.reloadFrom(saved.response.snippet)
            recordings.add(saved.response.recording)
            currentOnChanged(saved.response.snippet)
        }
    }
    LaunchedEffect(recordings) { recordings.messages.collect { snackbar.showSnackbar(it) } }

    // ---- Rhyme map ----
    val showMessage: (String) -> Unit = { message -> scope.launch { snackbar.showSnackbar(message) } }
    LaunchedEffect(mapVm) {
        mapVm.effects.collect { effect ->
            when (effect) {
                is MapEffect.Saved -> currentOnChanged(effect.snippet)
                is MapEffect.OpenPattern -> patternHost?.openPattern(snippet.id, effect.range)?.let { showMessage(rangeProblemText(it)) }
            }
        }
    }
    val mapOpen = mapState is MapOverlayState.Open
    // Edits re-run an open map (debounced in the ViewModel); closing it ends the pattern it opened.
    LaunchedEffect(mapOpen, state.rows.gridData) { if (mapOpen) mapVm.edited(state.rowLines.filterNotNull()) }
    LaunchedEffect(mapOpen) { if (!mapOpen) patternHost?.release() }
    DisposableEffect(patternHost) { onDispose { patternHost?.release() } }
    val openMapOnRow: (Int) -> Unit = { row ->
        mapVm.openRows(viewModel.state.value.rowLines, row, row)?.let { showMessage(mapRangeProblemText(it)) }
    }
    val stripActions = remember(mapVm, patternHost) {
        object : MapStripActions {
            override fun close() = mapVm.close()

            override fun setMatch(match: MatchKind) = mapVm.setMatch(match)

            override fun setPrefixMode(mode: PrefixMode) = mapVm.setPrefixMode(mode)

            override fun setStrength(strength: MapStrength) = mapVm.setStrength(strength)

            override fun focus(groupId: String) = mapVm.focus(groupId)

            override fun moveEdge(edge: MapEdge, delta: Int) {
                mapVm.moveEdge(edge, delta, viewModel.state.value.rowLines.filterNotNull())?.let { showMessage(mapRangeProblemText(it)) }
            }

            override fun useAsSlot(groupId: String) {
                mapVm.useAsSlot(groupId, patternHost?.board(snippet.id))?.let { edit -> patternHost?.addSlot(edit) }
            }
        }
    }
    val openMap = mapState as? MapOverlayState.Open
    val rowMarks = remember(openMap?.response, openMap?.focused, state.rowLines) { mapRowMarks(openMap?.response, state.rowLines, openMap?.focused) }
    val mapOverlay = EditorMapOverlay(
        open = openMap != null,
        marksFor = { row -> rowMarks.getOrNull(row).orEmpty() },
        strip = { if (openMap != null) MapControlStrip(openMap, state.rowLines, stripActions) },
        onClose = mapVm::close,
    )
    LifecycleEventEffect(Lifecycle.Event.ON_STOP) { recordings.stopPlayback() }

    val record: () -> Unit = {
        if (!flushing) {
            flushing = true
            recordings.stopPlayback()
            scope.launch {
                when (val flushed = viewModel.flushPendingEdits()) {
                    is ApiResult.Success -> {
                        currentOnChanged(flushed.value)
                        voice.open(VoiceTakeTarget.Append(snippet.id))
                    }
                    is ApiResult.Failure -> snackbar.showSnackbar("Save your edits first: ${flushed.error.userMessage()}")
                }
                flushing = false
            }
        }
    }

    CompositionLocalProvider(LocalAddToWordBank provides onAddToWordBank, LocalRhymesInLines provides openMapOnRow) {
        GridEditorScreen(
            state = state,
            actions = viewModel,
            onDiscard = onClose,
            modifier = modifier,
            snackbar = snackbar,
            topBarActions = {
                extraTopBarActions()
                ScoreExportMenu(container, snippet.id, hasScore = snippet.score != null, onMessage = { message -> scope.launch { snackbar.showSnackbar(message) } })
                NeedsConnectionButton("Record", record, enabled = !flushing && !state.isSaving)
            },
            header = { AlsoOnLine(snippet, onOpenCanvas) },
            scoreActions = viewModel,
            draftSheet = { onDraft, onDismiss ->
                // Online-only (from a recording); the local from-grid draft stays in the dialog.
                ScoreDraftSheet(
                    container,
                    snippet.id,
                    onDraft = { score ->
                        onDraft(score)
                        viewModel.save()
                    },
                    onDismiss = onDismiss,
                )
            },
            onDraftProblemShown = viewModel::acknowledgeDraftProblem,
            mapOverlay = mapOverlay,
            bottomPanel = {
                RecordingsSection(recordingsState, recordings, onCheckTranscript = { recording ->
                    recordings.stopPlayback()
                    onCheckTranscript(recording.id)
                })
            },
        )
    }
    VoiceCaptureHost(voice)
}
