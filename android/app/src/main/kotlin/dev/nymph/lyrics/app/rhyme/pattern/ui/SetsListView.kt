package dev.nymph.lyrics.app.rhyme.pattern.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.nymph.lyrics.app.rhyme.pattern.PatternSession
import dev.nymph.lyrics.app.rhyme.pattern.PatternViewModel
import dev.nymph.lyrics.app.rhyme.pattern.setBankText
import dev.nymph.lyrics.app.rhyme.pattern.setLine
import dev.nymph.lyrics.app.rhyme.pattern.setScoreText
import dev.nymph.lyrics.app.ui.theme.Palette
import dev.nymph.lyrics.logic.rhyme.label
import dev.nymph.lyrics.model.PatternSet
import dev.nymph.lyrics.model.RhymeBand

/** The open list never takes more than this, so the slot columns keep room below. */
private val SETS_MAX_HEIGHT = 168.dp

private val SET_APPLIED = Palette.Primary

/** The band dot's colour: perfect green, strong indigo, near amber, loose grey. */
private fun bandColor(band: RhymeBand): Color = when (band) {
    RhymeBand.PERFECT -> Palette.Fits
    RhymeBand.STRONG -> Palette.Primary
    RhymeBand.NEAR -> Color(0xFFF59E0B)
    RhymeBand.LOOSE -> Palette.Muted
}

/**
 * The ranked Sets list above the slot columns (open by default): each row shows the picks in slot
 * order with a band dot and the set score. Tap = the tray holds exactly that set (outlined while it
 * does); "+ bank" adds its words to the word bank. Sets reload with the columns.
 */
@Composable
fun SetsListView(
    session: PatternSession,
    open: Boolean,
    vm: PatternViewModel,
    onAddToBank: ((String) -> Unit)?,
    modifier: Modifier = Modifier,
) {
    val sets = session.shownSets
    Column(modifier.fillMaxWidth()) {
        Row(
            Modifier.fillMaxWidth().clickable(onClick = vm::toggleSets).padding(horizontal = 6.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(if (open) "Sets ▾" else "Sets ▸", fontWeight = FontWeight.Bold, fontSize = 12.sp)
            Text("  ${sets.size}", color = Palette.Muted, fontSize = 11.sp)
        }
        if (!open) return@Column
        if (sets.isEmpty()) {
            val note = when {
                session.loading -> "Searching…"
                session.shownColumns.isEmpty() -> "Sets appear with the slot lists."
                else -> "No sets: every slot needs at least one candidate."
            }
            Text(note, color = Palette.Muted, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp))
            return@Column
        }
        Column(Modifier.heightIn(max = SETS_MAX_HEIGHT).verticalScroll(rememberScrollState())) {
            sets.forEach { set -> SetRow(set, session.isSetInTray(set), vm, onAddToBank) }
        }
        HorizontalDivider(color = Palette.Border)
    }
}

@Composable
private fun SetRow(set: PatternSet, applied: Boolean, vm: PatternViewModel, onAddToBank: ((String) -> Unit)?) {
    val bank = setBankText(set)
    Row(
        Modifier
            .fillMaxWidth()
            .then(if (applied) Modifier.background(SET_APPLIED.copy(alpha = 0.15f)).border(BorderStroke(1.dp, SET_APPLIED)) else Modifier)
            .clickable { vm.useSet(set) }
            .padding(horizontal = 6.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(
            Modifier
                .size(8.dp)
                .background(bandColor(set.band), CircleShape)
                .semantics { contentDescription = "${set.band.label} band" },
        )
        Text(setLine(set), fontWeight = FontWeight.Bold, fontSize = 13.sp, maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        Text(setScoreText(set), fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = Palette.CellText)
        if (onAddToBank != null && bank != null) {
            Text("+ bank", fontSize = 11.sp, color = Palette.CellText, modifier = Modifier.clickable { onAddToBank(bank) }.padding(4.dp))
        }
    }
    HorizontalDivider(color = Palette.RowDivider)
}
