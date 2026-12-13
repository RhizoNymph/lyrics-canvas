package dev.nymph.lyrics.app.editor.map.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.nymph.lyrics.app.editor.map.mapRangeLabel
import dev.nymph.lyrics.app.editor.map.mapStatusText
import dev.nymph.lyrics.app.editor.map.rowNumber
import dev.nymph.lyrics.app.editor.map.slotNoticeText
import dev.nymph.lyrics.app.editor.map.strengthLabel
import dev.nymph.lyrics.app.ui.theme.MapPalette
import dev.nymph.lyrics.logic.rhyme.label
import dev.nymph.lyrics.logic.rhyme.map.MapChip
import dev.nymph.lyrics.logic.rhyme.map.MapEdge
import dev.nymph.lyrics.logic.rhyme.map.MapOverlayState
import dev.nymph.lyrics.logic.rhyme.map.MapStrength
import dev.nymph.lyrics.logic.rhyme.map.mapChips
import dev.nymph.lyrics.logic.rhyme.map.memberRows
import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode

/** What the strip's controls do; the editor host wires them to the map ViewModel and the pattern. */
interface MapStripActions {
    fun close()

    fun setMatch(match: MatchKind)

    fun setPrefixMode(mode: PrefixMode)

    fun setStrength(strength: MapStrength)

    fun focus(groupId: String)

    fun moveEdge(edge: MapEdge, delta: Int)

    fun useAsSlot(groupId: String)
}

/**
 * The map overlay's compact control strip above the editor rows: lines and their steppers,
 * Rhyme | Prefix, Sound | Spelling (prefix only), strength, close; then the group chips (tap =
 * highlight and list members, with "Use as slot" for groups on 2+ lines), the status and the last
 * "Use as slot" notice. [rowLines] numbers lines as the editor rows do.
 */
@Composable
internal fun MapControlStrip(state: MapOverlayState.Open, rowLines: List<GridLine?>, actions: MapStripActions, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxWidth(), color = colors.surfaceContainerHigh, tonalElevation = 2.dp) {
        Column(Modifier.padding(horizontal = 8.dp, vertical = 4.dp)) {
            Row(
                Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(mapRangeLabel(state.range, rowLines), fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Stepper("Add the line above", "↑+") { actions.moveEdge(MapEdge.START, -1) }
                Stepper("Drop the first line", "↑−") { actions.moveEdge(MapEdge.START, 1) }
                Stepper("Drop the last line", "↓−") { actions.moveEdge(MapEdge.END, -1) }
                Stepper("Add the line below", "↓+") { actions.moveEdge(MapEdge.END, 1) }
                Divider()
                Toggle("Rhyme", state.options.match == MatchKind.RHYME) { actions.setMatch(MatchKind.RHYME) }
                Toggle("Prefix", state.options.match == MatchKind.PREFIX) { actions.setMatch(MatchKind.PREFIX) }
                if (state.options.showsPrefixMode) {
                    Divider()
                    Toggle("Sound", state.options.prefixMode == PrefixMode.SOUND) { actions.setPrefixMode(PrefixMode.SOUND) }
                    Toggle("Spelling", state.options.prefixMode == PrefixMode.SPELLING) { actions.setPrefixMode(PrefixMode.SPELLING) }
                }
                Divider()
                MapStrength.entries.forEach { strength ->
                    Toggle(strengthLabel(strength), state.options.strength == strength, enabled = state.options.usesStrength) { actions.setStrength(strength) }
                }
                IconButton(onClick = actions::close) { Icon(Icons.Filled.Close, contentDescription = "Close rhyme map") }
            }
            if (state.loading) LinearProgressIndicator(Modifier.fillMaxWidth())
            mapStatusText(state.status, state.options)?.let { Text(it, style = MaterialTheme.typography.labelMedium, color = colors.onSurfaceVariant) }
            val response = state.response
            if (response != null && response.groups.isNotEmpty()) {
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    mapChips(response).forEach { chip -> GroupChip(chip, selected = chip.id == state.focused) { actions.focus(chip.id) } }
                }
            }
            val focused = state.focusedGroup
            if (focused != null) {
                val chip = response?.let { mapChips(it) }?.firstOrNull { it.id == focused.id }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        memberRows(focused).joinToString(" · ") { "L${rowNumber(it.gridIndex, rowLines)} ${it.text}" },
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = { actions.useAsSlot(focused.id) }, enabled = chip?.canUseAsSlot == true) { Text("Use as slot") }
                }
            }
            state.notice?.let { Text(slotNoticeText(it, rowLines), style = MaterialTheme.typography.labelMedium, color = colors.primary) }
        }
    }
}

@Composable
private fun Stepper(description: String, label: String, onClick: () -> Unit) {
    TextButton(onClick = onClick, modifier = Modifier.semantics { contentDescription = description }) {
        Text(label, fontFamily = FontFamily.Monospace)
    }
}

@Composable
private fun Toggle(label: String, selected: Boolean, enabled: Boolean = true, onClick: () -> Unit) {
    FilterChip(selected = selected, onClick = { if (!selected) onClick() }, enabled = enabled, label = { Text(label, fontSize = 12.sp) })
}

@Composable
private fun Divider() {
    Box(Modifier.size(1.dp, 20.dp).background(MaterialTheme.colorScheme.outlineVariant))
}

@Composable
private fun GroupChip(chip: MapChip, selected: Boolean, onClick: () -> Unit) {
    val surface = MaterialTheme.colorScheme.surface
    FilterChip(
        selected = selected,
        onClick = onClick,
        leadingIcon = { Box(Modifier.size(10.dp).background(MapPalette.colour(chip.colour, surface), CircleShape)) },
        label = { Text("${chip.label} ×${chip.memberCount} · ${chip.band.rhymeBand.label}", fontSize = 12.sp, fontFamily = FontFamily.Monospace) },
    )
}
