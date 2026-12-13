package dev.nymph.lyrics.app.rhyme.match

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.height
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.nymph.lyrics.app.ui.theme.Palette
import dev.nymph.lyrics.logic.rhyme.MatchChoice
import dev.nymph.lyrics.logic.rhyme.label
import dev.nymph.lyrics.logic.rhyme.prefixHighlight
import dev.nymph.lyrics.logic.rhyme.prefixMode
import dev.nymph.lyrics.logic.rhyme.withKind
import dev.nymph.lyrics.logic.rhyme.withMode
import dev.nymph.lyrics.model.MatchKind
import dev.nymph.lyrics.model.PrefixMode

/** The spelling highlight behind the shared leading letters. */
private val PREFIX_HIGHLIGHT: Color = Palette.RangeHighlight.copy(alpha = 0.35f)

/**
 * "[Rhyme | Prefix]" and, in prefix mode, "[Sound | Spelling]". Going back to prefix restores the
 * mode last picked here.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MatchToggle(choice: MatchChoice, onChange: (MatchChoice) -> Unit, modifier: Modifier = Modifier) {
    var lastMode by rememberSaveable { mutableStateOf(choice.prefixMode ?: PrefixMode.SOUND) }
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        SingleChoiceSegmentedButtonRow(Modifier.height(36.dp)) {
            MatchKind.entries.forEachIndexed { i, kind ->
                SegmentedButton(
                    selected = choice.kind == kind,
                    onClick = { if (choice.kind != kind) onChange(choice.withKind(kind, lastMode)) },
                    shape = SegmentedButtonDefaults.itemShape(i, MatchKind.entries.size),
                    icon = {},
                ) { Text(kind.label, fontSize = 12.sp) }
            }
        }
        val mode = choice.prefixMode ?: return@Row
        SingleChoiceSegmentedButtonRow(Modifier.height(36.dp)) {
            PrefixMode.entries.forEachIndexed { i, option ->
                SegmentedButton(
                    selected = mode == option,
                    onClick = {
                        lastMode = option
                        if (mode != option) onChange(choice.withMode(option))
                    },
                    shape = SegmentedButtonDefaults.itemShape(i, PrefixMode.entries.size),
                    icon = {},
                ) { Text(option.label, fontSize = 12.sp) }
            }
        }
    }
}

/** [text] with its first [prefixLetters] letters highlighted (spelling prefix); plain without a count. */
fun prefixAnnotated(text: String, prefixLetters: Int?): AnnotatedString {
    val split = prefixHighlight(text, prefixLetters) ?: return AnnotatedString(text)
    return buildAnnotatedString {
        withStyle(SpanStyle(background = PREFIX_HIGHLIGHT, textDecoration = null)) { append(split.head) }
        append(split.tail)
    }
}
