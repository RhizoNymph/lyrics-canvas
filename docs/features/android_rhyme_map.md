# Android Rhyme Map (editor entry)

Android client of the rhyme map's editor entry (canonical contract:
[rhyme_map.md](./rhyme_map.md), "Editor entry"). In the grid editor, "Rhymes in these lines" colours
the syllable cells that rhyme (or share a prefix) across the chosen lines, shows a compact control
strip with the groups, opens the rhyme sheet in pattern mode on the same lines when they are 2+, and
can turn a group into a pattern slot.

Branch `feat/android-editor-rhyme-map` (phase 2 of the rhyme-map round). Prefix / sets UI in the rhyme
sheet and word bank is the sibling `feat/android-prefix-and-sets`.

## Scope

- `POST /api/nlp/rhyme-map` repository (`HttpRhymeMapRepository`) behind the server-only gate
  (`GatedRhymeMapRepository`: `NeedsConnection` offline, which the overlay shows as a typed
  **unavailable** state).
- Entry points: **"Rhymes in these lines"** in the line field's text-selection toolbar (beside "Add to
  word bank"; the whole line counts), and **"Rhymes in this line"** in each row's ⋮ menu. The strip's
  line steppers grow or shrink the range (1..16 grid lines).
- Overlay state as a pure reducer in `:core:logic` (`reduceMap`), run by `RhymeMapViewModel`.
- Cell colouring in the editor grid: a translucent background and an underline per member syllable
  cell, from a 24-colour palette with a dark and a light set (`MapPalette`).
- Control strip: line label and steppers, **Rhyme | Prefix**, **Sound | Spelling** (prefix only),
  strength **Near / Strong / Perfect** (0.75 / 0.85 / 0.95 -> `min_score`; disabled for spelling),
  close, group chips (colour dot, label, ×members, band), status line, "Use as slot" notice. Tapping a
  chip highlights its group (others dimmed) and lists its members (`L3 steady · L4 ready`).
- 2+ lines: the rhyme sheet opens over the editor in **pattern mode** on the same range (existing
  detect, the canvas entry's `PatternViewModel`).
- **Use as slot** on a focused group covering 2+ lines: the last member on each line becomes one new
  slot through the pattern slot reducer (`SlotEdit.NewSlotFrom`); a refusal shows the reducer's reason.
- Close on back (after the cell selection) or the strip's ×; while open, edits re-run the map
  600 ms after the last change.

## Non-scope

- The backend route and algorithm (`feat/rhyme-map-backend`); the web overlay (`feat/web-editor-rhyme-map`).
- The Rhyme | Prefix switch, sets list and word bank prefix view (`feat/android-prefix-and-sets`).
- Multi-line text selection: the Android editor edits one row at a time, so a selection always touches
  one line; the strip's steppers extend it instead.
- Spelling `min_prefix_letters` control (always the default 3).
- Persisting a map; closing drops it (the options are kept for the next open in the same editor visit).

## Data / control flow

```
Line field selection toolbar "Rhymes in these lines" / row ⋮ "Rhymes in this line"
  -> LocalRhymesInLines(row) (provided by GridEditorRoute)
  -> RhymeMapViewModel.openRows(rowLines, row, row)
       mapRangeForRows: rows -> grid lines (blank rows have none), 1..16 lines, >= 1 with words
       Invalid -> snackbar (mapRangeProblemText), overlay unchanged
       Ok -> dispatch(Show(target, range))  [reduceMap: Open, Loading(null), generation + 1]
fetch(generation)                         (a newer fetch cancels the older one)
  flush = GridEditorViewModel.flushPendingEdits   (the server maps the SAVED snippet)
     Failure -> Answered(gen, Failure(saveFailure)) -> Failed(SaveFailed) / Unavailable
     Success -> effect Saved(snippet) (only when it changed) -> onSnippetChanged -> canvas.replaceSnippet
                effect OpenPattern(range) when opened from rows / steppers and range >= 2 lines
                POST /api/nlp/rhyme-map (mapRequest: match, prefix_mode, min_prefix_letters 3, min_score)
                -> Answered(gen, Map | Failure(toMapFailure))
  reduceMap drops an Answered whose generation is not the current one
OpenPattern -> PatternSheetHost.openPattern -> PatternViewModel.enterRange(snippet, start, end, seed)
     (patternRange: 2..16 lines, >= 2 with words; the same range keeps the session) -> sheet shown
     RangeProblem -> snackbar (rangeProblemText)
Strip: setMatch / setPrefixMode / setStrength -> re-run, map cleared while loading, focus dropped
       moveEdge(edge, ±1) -> MapRange.moved -> SetRange -> re-run + OpenPattern
       chip tap -> Focus(id) (toggle) ; "Use as slot" -> useAsSlot(id, host.board(snippet))
          planUseAsSlot: useAsSlotSpans (last member per line, >= 2 lines) -> applySlotEdit pre-check
          Apply(edit, letter) -> notice Added(letter); host.addSlot(edit) -> PatternViewModel.edit -> sheet shown
          Blocked(notice) -> NeedsTwoLines | PatternNotReady | OutsidePattern | AlreadySlot | Refused(reason)
Edits while open: LaunchedEffect(gridData) -> edited(gridLines) -> conflated channel -> debounce 600 ms
       -> lines differ from the mapped ones -> Edited(lines): range clamped (closed when no line with
          words is left), map and focus kept while loading -> fetch (flush + map)
Cells: mapRowMarks(response, rowLines, focused) -> per row: mapCellMarks(response, gridIndex, cells)
       cellsMatch(editor cells, response grid_line cells) ? cell_index : (word_index, syllable_index)
       -> CellStrip(marks) -> Modifier.mapMark (tint + underline; focused thicker, others dimmed)
Close: back (GridEditorScreen BackHandler: staff selection, cell selection, map, active row, save) or ×
       -> close(): job cancelled, Closed(generation, options) -> PatternSheetHost.release (ends the
          pattern session the map started, hides the sheet). Leaving the editor releases too.
```

The rhyme sheet over the editor (`EditorRhymeSheet`) is a `ModalBottomSheet` with the existing
`RhymeSidebar`, fed by the canvas back-stack entry's `RhymeViewModel` and `PatternViewModel` (shared
with the canvas screen through `rhymeViewModel` / `patternViewModel`). Dismissing it only hides it
(the session stays so "Use as slot" works); its close button ends the session.

## Files

Paths under `android/`.

| Module | File | Role / key exports |
|---|---|---|
| `:core:model` | `model/RhymeMap.kt` (spec branch) | `RhymeMapRequest`, `RhymeMapResponse`, `MapGroup`, `MapMember`, `MapSyllableRef`, `MapBand`, `MapLimits`, `RhymeMapErrorCode` |
| `:core:logic` | `logic/rhyme/map/MapRange.kt` | `MapRange` (internal constructor), `MapRangeProblem`, `MapRangeCheck`, `mapRange`, `rowGridIndexes`, `rowOfGridIndex`, `mapRangeForRows`, `MapEdge`, `MapRange.moved`, `MapRange.clampedTo` |
| | `logic/rhyme/map/MapOptions.kt` | `MapStrength` (0.75 / 0.85 / 0.95), `MapOptions` (`showsPrefixMode`, `usesStrength`), `MapTarget`, `mapRequest` |
| | `logic/rhyme/map/MapError.kt` | sealed `MapError` (`RangeInvalid`, `NotFound`, `Invalid`, `SaveFailed`, `Network`, `Server`, `Unexpected`), sealed `MapFailure` (`Unavailable`, `Failed`), `toMapFailure`, `saveFailure` |
| | `logic/rhyme/map/MapOverlay.kt` | sealed `MapStatus` (`Loading(previous)`, `Ready`, `Unavailable`, `Failed`), `MapAnswer`, sealed `MapOverlayState` (`Closed`, `Open`: `response`, `loading`, `request`, `focusedGroup`), sealed `MapEvent`, `reduceMap` |
| | `logic/rhyme/map/MapCells.kt` | `MarkEmphasis`, `CellMark`, `cellsMatch`, `editorCellOf`, `mapCellMarks`, `mapRowMarks`, `MapChip`, `mapChips`, `MemberRow`, `memberRows` |
| | `logic/rhyme/map/MapSlot.kt` | `useAsSlotSpans`, sealed `SlotNotice`, sealed `UseAsSlotPlan` (`Apply`, `Blocked`), `planUseAsSlot` |
| | `logic/rhyme/pattern/SlotEdit.kt` | `SlotEdit.NewSlotFrom(members)` added to the slot reducer (spans kept whole, overlapping members leave their slots, placed in order, same refusals) |
| `:core:data` | `data/repository/RhymeMapRepository.kt` | `RhymeMapRepository` (`map`), `HttpRhymeMapRepository` |
| `:core:sync` | `sync/repo/GatedRhymeMapRepository.kt` | Server-only wrapper (`NeedsConnection` while the gate is closed) |
| `:app` | `di/AppContainer.kt` | `rhymeMap` (gated HTTP repository) |
| | `editor/map/RhymeMapViewModel.kt` | `MAP_RERUN_DEBOUNCE_MS` (600), sealed `MapEffect` (`Saved`, `OpenPattern`), `RhymeMapViewModel(target, repo, flush, debounceMs)`: `openRows`, `moveEdge`, `close`, `setMatch`, `setPrefixMode`, `setStrength`, `focus`, `edited`, `useAsSlot` |
| | `editor/map/MapPatternHost.kt` | `MapPatternHost` (`board`, `openPattern`, `addSlot`, `release`), `PatternSheetHost` (`sheetOpen`, `hideSheet`) |
| | `editor/map/MapMessages.kt` | `mapRangeProblemText`, `mapStatusText`, `strengthLabel`, `mapRangeLabel`, `rowNumber`, `slotNoticeText` |
| | `editor/map/ui/MapControlStrip.kt` | `MapStripActions`, `MapControlStrip` |
| | `editor/map/ui/MapCellMark.kt` | `Modifier.mapMark` |
| | `editor/map/ui/EditorRhymeSheet.kt` | `EditorRhymeSheet` (rhyme sheet over the editor) |
| | `ui/theme/MapPalette.kt` | `MapPalette` (`DARK`, `LIGHT`, tint alphas, `DIMMED_ALPHA`, `isDark`, `colour`, `tintAlpha`) |
| | `editor/GridEditorRoute.kt` | `patternHost` parameter; map ViewModel, effects, edit re-runs, strip actions, `LocalRhymesInLines` |
| | `editor/ui/GridEditorScreen.kt` | `EditorMapOverlay` (open, `marksFor`, strip, `onClose`); strip above the rows; back closes the map |
| | `editor/ui/EditorRow.kt`, `CellStrip.kt`, `ActiveLineField.kt`, `SelectionActions.kt` | `RowModel.mapMarks`, `CellStrip(marks)`, the selection toolbar item, `LocalRhymesInLines`, the row menu item |
| | `rhyme/RhymeViewModels.kt` | `rhymeViewModel`, `patternViewModel` (canvas-entry scoped; used by `CanvasScreen` and the editor) |
| | `rhyme/pattern/PatternViewModel.kt` | `enterRange(snippetId, start, end, seed): RangeProblem?` (the only change there) |
| | `nav/AppNavHost.kt` | `EditorDestination`: shared rhyme / pattern ViewModels, `PatternSheetHost`, `EditorRhymeSheet` |

Tests: `:core:logic` `MapRangeTest`, `MapOverlayTest`, `MapCellsTest` + `MapRowMarksTest`,
`MapSlotTest`, `MapErrorTest` (fixtures `MapFixtures.kt`), `SlotEditNewSlotFromTest`; `:core:data`
`RhymeMapRepositoryTest` (MockWebServer); `:core:sync` `GatedRhymeMapRepositoryTest`; `:app`
`RhymeMapViewModelTest` (fakes in `MapFakes.kt`), `PatternSheetHostTest`, `MapMessagesTest`,
`MapPaletteTest`.

## Invariants and constraints

- The overlay state only changes through `reduceMap`; its generation only grows; an answer for an
  older generation never shows. Options survive closing.
- The map request always describes the saved snippet: every request first saves pending edits, and a
  failed save shows `SaveFailed` without asking for a map.
- A `MapRange` always has 1..16 grid lines inside the snippet with at least one line with words.
  Grid line indexes (the server's `line_index`) skip blank editor rows; labels use editor row numbers.
- A cell is coloured only from a group in the palette (colour 0..23) and only at a cell the editor
  still has: by `cell_index` while the editor line matches the mapped one, else by word and syllable.
- Each cell shows at most one group (the first wins; the server never sends two).
- "Use as slot" only reaches the pattern after the slot reducer accepted it on the current board;
  the pattern's own order rules apply and a refusal leaves the board unchanged.
- Offline, the map sends nothing and shows "The rhyme map needs connection."
- Overlay state lives in `RhymeMapViewModel`, never in the snippet.
- Edits re-run only while open, 600 ms after the last edit, and only when the grid lines differ from
  the ones last mapped.

## Not verified on a device

Built and unit-tested only (no emulator run in this branch): the selection-toolbar item next to "Add
to word bank", the strip layout on a phone width, the colours on the real theme, the rhyme sheet over
the editor, back-button order, and the backend round trip (the route is built in parallel).
