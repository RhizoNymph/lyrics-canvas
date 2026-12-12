package dev.nymph.lyrics.app.ui.theme

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import kotlin.math.cbrt
import kotlin.math.pow
import kotlin.math.sqrt

/** The overlay palette's readability rules, checked with plain sRGB maths. */
class MapPaletteTest {
    private fun channels(argb: Long): List<Double> = listOf(16, 8, 0).map { ((argb shr it) and 0xFF).toDouble() / 255.0 }

    private fun linear(c: Double): Double = if (c <= 0.04045) c / 12.92 else ((c + 0.055) / 1.055).pow(2.4)

    private fun luminance(argb: Long): Double = channels(argb).map(::linear).let { (r, g, b) -> 0.2126 * r + 0.7152 * g + 0.0722 * b }

    private fun contrast(a: Long, b: Long): Double {
        val (lo, hi) = listOf(luminance(a), luminance(b)).sorted()
        return (hi + 0.05) / (lo + 0.05)
    }

    /** [fg] at [alpha] over the opaque [bg]. */
    private fun over(fg: Long, bg: Long, alpha: Float): Long {
        val f = channels(fg)
        val b = channels(bg)
        val mixed = f.indices.map { i -> Math.round((f[i] * alpha + b[i] * (1 - alpha)) * 255) }
        return (0xFFL shl 24) or (mixed[0] shl 16) or (mixed[1] shl 8) or mixed[2]
    }

    private fun lab(argb: Long): List<Double> {
        val (r, g, b) = channels(argb).map(::linear)
        val x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
        val y = 0.2126 * r + 0.7152 * g + 0.0722 * b
        val z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
        fun f(t: Double) = if (t > 0.008856) cbrt(t) else 7.787 * t + 16.0 / 116.0
        return listOf(116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z)))
    }

    private fun deltaE(a: Long, b: Long): Double = lab(a).zip(lab(b)).sumOf { (p, q) -> (p - q) * (p - q) }.let(::sqrt)

    /** The app's dark surface / text and Material's default light surfaces / text. */
    private val darkSurface = 0xFF1A1A2EL
    private val darkText = 0xFFE0E0E0L
    private val lightSurfaces = listOf(0xFFFFFBFEL, 0xFFFEF7FFL, 0xFFFFFFFFL)
    private val lightText = 0xFF1C1B1FL

    @Test
    fun `both sets have 24 distinct colours`() {
        assertEquals(24, MapPalette.DARK.size)
        assertEquals(24, MapPalette.LIGHT.size)
        assertEquals(24, MapPalette.DARK.toSet().size)
        assertEquals(24, MapPalette.LIGHT.toSet().size)
    }

    @Test
    fun `underlines stand out from the surface at 3 to 1`() {
        MapPalette.DARK.forEach { assertTrue(contrast(it, darkSurface) >= 3.0, "dark ${it.toString(16)}") }
        lightSurfaces.forEach { surface -> MapPalette.LIGHT.forEach { assertTrue(contrast(it, surface) >= 3.0, "light ${it.toString(16)} on ${surface.toString(16)}") } }
    }

    @Test
    fun `text stays readable over the tinted cells at 4 and a half to 1`() {
        MapPalette.DARK.forEach { assertTrue(contrast(darkText, over(it, darkSurface, MapPalette.DARK_TINT_ALPHA)) >= 4.5, "dark ${it.toString(16)}") }
        lightSurfaces.forEach { surface ->
            MapPalette.LIGHT.forEach { assertTrue(contrast(lightText, over(it, surface, MapPalette.LIGHT_TINT_ALPHA)) >= 4.5, "light ${it.toString(16)}") }
        }
    }

    @Test
    fun `any two colours of a set are told apart and the first eight far apart`() {
        for (set in listOf(MapPalette.DARK, MapPalette.LIGHT)) {
            for (i in set.indices) {
                for (j in i + 1 until set.size) {
                    val d = deltaE(set[i], set[j])
                    assertTrue(d >= 12.0, "${set[i].toString(16)} / ${set[j].toString(16)}: $d")
                    if (j < 8) assertTrue(d >= 30.0, "first eight ${set[i].toString(16)} / ${set[j].toString(16)}: $d")
                }
            }
        }
    }
}
