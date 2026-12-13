package dev.nymph.lyrics.logic.rhyme.map

import dev.nymph.lyrics.model.CanvasId
import dev.nymph.lyrics.model.GridCell
import dev.nymph.lyrics.model.GridLine
import dev.nymph.lyrics.model.MapBand
import dev.nymph.lyrics.model.MapGroup
import dev.nymph.lyrics.model.MapMember
import dev.nymph.lyrics.model.MapSyllableRef
import dev.nymph.lyrics.model.PatternLine
import dev.nymph.lyrics.model.PatternWord
import dev.nymph.lyrics.model.RhymeMapResponse
import dev.nymph.lyrics.model.SnippetId

/** Shared rhyme-map test data. */
object MapFx {
    val TARGET = MapTarget(CanvasId("c1"), SnippetId("s1"))

    /** One cell per word (word index = position). */
    fun line(text: String): GridLine {
        val words = text.split(" ").filter { it.isNotEmpty() }
        return GridLine(words.mapIndexed { i, w -> GridCell(syllable = w, stress = 1, wordIndex = i) }, words.size, text)
    }

    /** A line of rests only (no words). */
    val RESTS: GridLine = GridLine(listOf(GridCell.REST, GridCell.REST), 0, "_ _")

    /** "steady ready": stead|y, rest, read|y (cells 0..4). */
    val SPLIT: GridLine = GridLine(
        listOf(
            GridCell("stead", 1, 0), GridCell("y", 0, 0), GridCell.REST, GridCell("read", 1, 1), GridCell("y", 0, 1),
        ),
        4,
        "steady _ ready",
    )

    fun lines(vararg texts: String): List<GridLine> = texts.map { line(it) }

    fun patternLine(index: Int, grid: GridLine): PatternLine {
        val words = grid.rawText.split(" ").filter { it.isNotEmpty() && it != "_" }
        return PatternLine(index, grid.rawText, words.mapIndexed { i, w -> PatternWord(i, w, 1, "1") }, grid)
    }

    fun ref(cell: Int, word: Int = cell, syllable: Int = 0): MapSyllableRef = MapSyllableRef(cell, word, syllable)

    fun member(line: Int, start: Int, end: Int = start + 1, text: String = "w$line.$start", syllables: List<MapSyllableRef> = listOf(ref(start))): MapMember =
        MapMember(line, start, end, text, syllables)

    fun group(id: String, colour: Int, vararg members: MapMember, label: String = id.uppercase(), band: MapBand = MapBand.STRONG): MapGroup =
        MapGroup(id, colour, label, members.toList(), 0.9, band, 1, members.map { it.lineIndex }.toSet().size)

    fun response(lines: List<PatternLine>, vararg groups: MapGroup): RhymeMapResponse = RhymeMapResponse(lines, groups.toList(), elapsedMs = 2.0)
}
