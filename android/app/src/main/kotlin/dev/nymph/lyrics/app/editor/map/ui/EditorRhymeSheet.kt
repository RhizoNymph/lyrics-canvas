package dev.nymph.lyrics.app.editor.map.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.ui.Modifier
import dev.nymph.lyrics.app.editor.map.PatternSheetHost
import dev.nymph.lyrics.app.rhyme.RhymeViewModel
import dev.nymph.lyrics.app.rhyme.pattern.PatternViewModel
import dev.nymph.lyrics.app.rhyme.ui.RhymeSidebar
import dev.nymph.lyrics.app.tags.TagsUiState
import dev.nymph.lyrics.app.ui.theme.Palette

/**
 * The rhyme sheet over the editor, in pattern mode on the map's lines (the canvas entry's rhyme and
 * pattern ViewModels). Shown while [host] says so and a pattern session exists; dismissing it only
 * hides it, and its close button ends the session.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun EditorRhymeSheet(
    host: PatternSheetHost,
    rhymeVm: RhymeViewModel,
    patternVm: PatternViewModel,
    tags: TagsUiState<*>,
    onAddToBank: ((String) -> Unit)?,
) {
    val rhyme by rhymeVm.state.collectAsStateWithLifecycle()
    val pattern by patternVm.state.collectAsStateWithLifecycle()
    if (!host.sheetOpen || pattern.session == null) return
    ModalBottomSheet(
        onDismissRequest = host::hideSheet,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = false),
        containerColor = Palette.Sidebar,
    ) {
        RhymeSidebar(rhyme, rhymeVm, pattern, patternVm, tags, onClose = host::release, onAddToBank = onAddToBank, modifier = Modifier.fillMaxSize())
    }
}
