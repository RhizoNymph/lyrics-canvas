package dev.nymph.lyrics.app.editor.map.ui

import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import dev.nymph.lyrics.app.ui.theme.MapPalette
import dev.nymph.lyrics.logic.rhyme.map.CellMark
import dev.nymph.lyrics.logic.rhyme.map.MarkEmphasis

/**
 * A rhyme-map cell: its group colour as a translucent background and a solid underline (thicker
 * for the focused group; faded for the others while one is focused). [surface] picks the palette.
 */
internal fun Modifier.mapMark(mark: CellMark, surface: Color): Modifier = drawBehind {
    val colour = MapPalette.colour(mark.colour, surface)
    val fade = if (mark.emphasis == MarkEmphasis.DIMMED) MapPalette.DIMMED_ALPHA else 1f
    drawRect(colour.copy(alpha = MapPalette.tintAlpha(surface) * fade))
    val stroke = (if (mark.emphasis == MarkEmphasis.FOCUSED) 5.dp else 3.dp).toPx()
    drawRect(colour.copy(alpha = fade), topLeft = Offset(0f, size.height - stroke), size = Size(size.width, stroke))
}
