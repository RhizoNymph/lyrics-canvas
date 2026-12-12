package dev.nymph.lyrics.app.ui.theme

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import dev.nymph.lyrics.model.MapLimits

/**
 * The rhyme map's 24 group colours (`MapGroup.colour` indexes them), one set per theme. Each colour
 * is drawn as a solid underline and as a translucent cell background under the theme's text, so:
 * every underline keeps at least 3:1 contrast with the surface, the text over the tinted cell at
 * least 4.5:1, and any two colours of a set stay apart (CIE76 delta E >= 12). The order spreads the
 * first colours far apart, since most maps have few groups. Hues are Tailwind's 300 / 500 (dark) and
 * 600-700 / 800-900 (light) shades of 12 families.
 */
object MapPalette {
    /** For dark surfaces. */
    val DARK: List<Long> = listOf(
        0xFFFDBA74, 0xFF8B5CF6, 0xFF14B8A6, 0xFFEC4899, 0xFFBEF264, 0xFF7DD3FC,
        0xFFF97316, 0xFFFDA4AF, 0xFFF0ABFC, 0xFFD946EF, 0xFF3B82F6, 0xFF78716C,
        0xFF6EE7B7, 0xFF0EA5E9, 0xFFD6D3D1, 0xFF84CC16, 0xFFC4B5FD, 0xFFF9A8D4,
        0xFFFCD34D, 0xFF10B981, 0xFFF59E0B, 0xFF5EEAD4, 0xFF93C5FD, 0xFFF43F5E,
    )

    /** For light surfaces. */
    val LIGHT: List<Long> = listOf(
        0xFFEA580C, 0xFF5B21B6, 0xFF134E4A, 0xFF9D174D, 0xFF4D7C0F, 0xFF0284C7,
        0xFF9A3412, 0xFFE11D48, 0xFFC026D3, 0xFF86198F, 0xFF1E40AF, 0xFF292524,
        0xFF059669, 0xFF075985, 0xFF57534E, 0xFF365314, 0xFF7C3AED, 0xFFDB2777,
        0xFFB45309, 0xFF065F46, 0xFF78350F, 0xFF0F766E, 0xFF2563EB, 0xFF9F1239,
    )

    /** Background tint over the surface, per theme. */
    const val DARK_TINT_ALPHA: Float = 0.30f
    const val LIGHT_TINT_ALPHA: Float = 0.22f

    /** Extra fade for the cells of groups other than the focused one. */
    const val DIMMED_ALPHA: Float = 0.35f

    init {
        check(DARK.size == MapLimits.MAX_GROUPS && LIGHT.size == MapLimits.MAX_GROUPS)
    }

    /** True for a dark surface (the app's theme is dark; a light scheme picks the light set). */
    fun isDark(surface: Color): Boolean = surface.luminance() < 0.5f

    /** Group colour [index] (0..23, wrapped) for a theme with [surface]. */
    fun colour(index: Int, surface: Color): Color {
        val set = if (isDark(surface)) DARK else LIGHT
        return Color(set[Math.floorMod(index, set.size)])
    }

    fun tintAlpha(surface: Color): Float = if (isDark(surface)) DARK_TINT_ALPHA else LIGHT_TINT_ALPHA
}
