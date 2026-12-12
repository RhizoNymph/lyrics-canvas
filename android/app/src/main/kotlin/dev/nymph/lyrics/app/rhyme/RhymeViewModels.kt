package dev.nymph.lyrics.app.rhyme

import androidx.compose.runtime.Composable
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.viewmodel.compose.LocalViewModelStoreOwner
import androidx.lifecycle.viewmodel.compose.viewModel
import dev.nymph.lyrics.app.canvas.CanvasViewModel
import dev.nymph.lyrics.app.di.AppContainer
import dev.nymph.lyrics.app.rhyme.pattern.PatternViewModel

/**
 * The canvas entry's rhyme sheet ViewModel. The canvas screen and the editor (whose rhyme map opens
 * pattern mode) share it through [owner], the canvas back-stack entry.
 */
@Composable
fun rhymeViewModel(
    container: AppContainer,
    canvas: CanvasViewModel,
    owner: ViewModelStoreOwner = checkNotNull(LocalViewModelStoreOwner.current),
): RhymeViewModel = viewModel(owner) { RhymeViewModel(canvas, container.nlp, container.snippets, orders = container.rhymeOrders, rhythm = container.rhythmFit, matches = container.rhymeMatches) }

/** The canvas entry's pattern-mode ViewModel, shared like [rhymeViewModel]. */
@Composable
fun patternViewModel(
    container: AppContainer,
    canvas: CanvasViewModel,
    owner: ViewModelStoreOwner = checkNotNull(LocalViewModelStoreOwner.current),
): PatternViewModel = viewModel(owner) { PatternViewModel(canvas, container.rhymePatterns, container.snippets, orders = container.rhymeOrders, matches = container.rhymeMatches) }
