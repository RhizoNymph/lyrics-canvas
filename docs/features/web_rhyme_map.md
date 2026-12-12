# Web Rhyme Map (editor entry)

Web client of the rhyme map, contract section 5 "Editor entry" of [rhyme_map.md](./rhyme_map.md). In the
inline grid editor the user selects one or more lines and picks **"Rhymes in these lines"**. The syllable
cells that rhyme (or share a prefix) across those lines are coloured by group. A strip under the editor
header holds the controls and one chip per group. With 2 or more lines the rhyme sidebar also opens in
Pattern mode on the same lines, so the slot columns and the sets list sit next to the map. A group that
covers 2+ lines can become a pattern slot ("Use as slot").

The endpoint, the grouping algorithm and the wire shapes are canonical in [rhyme_map.md](./rhyme_map.md).
Pattern mode is [web_rhyme_patterns.md](./web_rhyme_patterns.md). The selection menu is shared with the
word bank's "Add to word bank" ([web_word_bank.md](./web_word_bank.md)).

## Scope

- `api/rhymeMap.ts`: `POST /api/nlp/rhyme-map` over an injected axios instance, rejecting only with
  `RhymeMapError`. Bound in `api/client.ts` as `rhymeMapApi`.
- `rhymeMapStore`: the overlay state (its own store, never in the snippet). It holds the target lines,
  the request result (the previous map stays visible while a new one loads), the focused chip, the
  options (match, prefix mode, strength), and the "Use as slot" notice.
- Selections that can be mapped:
  - text in the active row's input, or just its caret for the shortcut;
  - a cell chunk;
  - a **row span**, made by shift-clicking a cell on another row.

  A selection always extends to whole lines. A single line is allowed (internal rhymes).
- "Rhymes in these lines" appears in the selection menu next to "Add to word bank". The menu is the
  context menu on the input, or on the grid when cells or a row span are selected. The shortcut is
  Ctrl/Cmd+Shift+M, with Alt+Shift+M as a fallback.
- Cell colouring from `syllables[].cell_index`. The palette has 24 colours, with dark and light tokens.
  A line whose cells changed since the response is left uncoloured.
- The control strip:
  - Rhyme | Prefix;
  - Sound | Spelling (prefix only);
  - strength Near / Strong / Perfect, sent as `min_score` 0.75 / 0.85 / 0.95. It is hidden for spelling,
    which ignores `min_score`;
  - status, and a close button;
  - group chips showing colour, label, member count and band. Tapping a chip highlights its group (the
    others are dimmed) and lists its members by line, with "Use as slot".
- 2+ lines with words also open the rhyme sidebar in Pattern mode on the same range, through the existing
  `rhymePatternStore.enter`.
- "Use as slot" builds a slot from the group's last member on each line. It goes through the existing
  slot reducer as `new_slot` + `add` + `extend` edits, applied all or nothing. A refusal shows the
  reducer's message.
- The map closes on Esc, on the close button, or when the editor closes. Edits re-run it after 600 ms
  while it is open.

## Non-scope

- The backend endpoint and the grouping (`feat/rhyme-map-backend`).
- The sidebar Rhyme | Prefix switch and the sets list (`feat/web-prefix-and-sets`), and Android.
- Pattern mode does not follow the map. After edits or option changes it stays on the range it was
  opened with (as in web_rhyme_patterns). Mapping again re-enters it.
- Multi-line selection by dragging native text. Rows are selected with shift-click, because the grid
  cells are not text-selectable (they drag chunks).
- A light theme for the app. The editor is dark-only, so it uses `EDITOR_MAP_THEME = 'dark'`. The light
  tokens are defined and tested for when a light theme lands.
- Weights and dialect overrides are never sent.

## Data and control flow

```
selection in InlineGridEditor
  input (text or caret)  -> MapSelection {kind:'text', row}
  cell chunk             -> {kind:'cells', row}
  shift-click other row  -> shiftClickRows -> rowSpan -> {kind:'rows', anchorRow, focusRow}
                            (rows tinted; plain click / double-click / Esc clears it)
trigger: Ctrl/Cmd+Shift+M | Alt+Shift+M (isRhymeMapShortcut, on `code`)
         or context menu -> selectionMenuItems -> EditorBankMenu items
  -> mapRangeFor(selection, {texts, grids})            (lib/rhyme/map/range.ts)
       whole rows; blank rows skipped; server line = count of non-blank rows before it
       no non-blank row -> no_lines; > 16 lines -> too_many_lines; no word -> no_words (menu item disabled,
       or the editor notice for the shortcut)
       ok -> {rows, range {lineStart, lineEnd}, patternRange: 2+ lines with words}
  -> rhymeMapStore.open(snippetId, range)
       view = open{target, rows, result: loading{previous: null}, focusedGroupId: null}
       patternRange -> uiStore.openRhymeSidebar() now (the sidebar mounts)
       run(): editorBridge(snippetId).flush()        (the server maps the stored snippet: save first)
              failure -> failed{save_failed}
              afterSave (patternRange) -> rhymePatternStore.enter(snippetId, range)  (detect sees the edits)
              POST /api/nlp/rhyme-map buildMapRequest(target, options)
                {canvas_id, snippet_id, line_start, line_end, min_score, match? (prefix), prefix_mode? (spelling)}
              -> ready{response} | failed{RhymeMapError}; a stale answer (requestSeq) is dropped
                 the focused chip is kept if its group id still exists

useEditorRhymeMap (per render)
  mapCellMarks(response, editor rows)                   (lib/rhyme/map/cells.ts)
    per response line: editor row via rowOfLine; cells differ from response grid_line -> staleRows (uncoloured)
    per group/member/syllable: row -> cell_index -> {groupId, colour}; first group wins a cell
  paintMarks(marks, focusedGroupId, 'dark') -> mapSwatch(colour, theme, dimmed)   -> GridRow paint prop
    (translucent fill behind the syllable text, 3px underline; solid for colours 0..11, dashed for 12..23)

edits while open (rows.lines or rows.gridData change, including the API syllabify merge)
  -> 600 ms -> mapRangeFor({kind:'rows'} over view.rows, current editor lines) -> rhymeMapStore.rerun(check)
       ok -> same flow as run() (target updated), no Pattern re-entry; not ok -> failed{range_invalid}, no request
controls -> setMatch / setPrefixMode / setStrength -> options -> run() when open
chip tap -> focusGroup(id) (again: unfocus) -> others dimmed, member list with "Use as slot"
"Use as slot" -> rhymeMapStore.useAsSlot(groupId)
  useAsSlotCheck(group, patternView, target): members on 2+ lines (else one_line); pattern ready on the same
    canvas/snippet with every member line inside the session (else pattern_off / pattern_loading / other_range)
  slotMembersOf(group): last member per line, line order
  useAsSlotEdits(edit, members): new_slot(first) [+ extend], then add + [extend] per other member, slot id u<nextUserId>
  rhymePatternStore.editAll(edits) -> applySlotEdits (all or nothing)
    refused -> describeSlotEditError (new slot named "(new)") -> pattern notice + map notice
    ok -> new slot in the pattern view -> useRhymePatternQuery re-suggests; map notice "Added slot from ..."
Esc (editor, not in an input): cell selection -> row span -> map (close) -> active row -> save & close
close button -> close(); editor unmount -> close() if the map is on this snippet
click outside the editor: [data-keep-editor-open] as before, and while the map is open,
  [data-rhyme-sidebar] (the rhyme sidebar) keeps the editor open
```

## Files

| File | Role | Key exports |
|---|---|---|
| `frontend/src/api/rhymeMap.ts` | The endpoint over an injected axios instance | `createRhymeMapApi`, `RhymeMapApi` |
| `frontend/src/api/client.ts` | Binds it | `rhymeMapApi` |
| `frontend/src/lib/rhyme/map/errors.ts` | Typed failures | `RhymeMapError`, `RhymeMapErrorKind`, `toRhymeMapError`, `describeRhymeMapError` |
| `frontend/src/lib/rhyme/map/options.ts` | Controls and request building | `MapOptions`, `MapStrength`, `MAP_STRENGTHS`, `STRENGTH_MIN_SCORE`, `DEFAULT_MAP_OPTIONS`, `MapTarget`, `buildMapRequest` |
| `frontend/src/lib/rhyme/map/range.ts` | Selections, row and line mapping, action enablement | `MapSelection`, `EditorLines`, `RowRange`, `RowSpan`, `MapRangeCheck`, `mapRangeFor`, `lineIndexOfRow`, `rowOfLine`, `selectionRows`, `shiftClickRows`, `describeMapRangeProblem` |
| `frontend/src/lib/rhyme/map/cells.ts` | Response to coloured cells, stale-line guard, members by line | `mapCellMarks`, `CellMark`, `RowMarks`, `MapCells`, `membersByLine` |
| `frontend/src/lib/rhyme/map/slot.ts` | "Use as slot" members, edits and enablement | `slotMembersOf`, `useAsSlotEdits`, `useAsSlotCheck`, `UseAsSlotCheck`, `describeUseAsSlotProblem` |
| `frontend/src/lib/rhyme/map/keys.ts` | Shortcut | `isRhymeMapShortcut`, `RHYME_MAP_SHORTCUT_LABEL` |
| `frontend/src/lib/rhyme/map/fixtures.ts` | Test fixtures | `mmember`, `mgroup`, `mresponse` |
| `frontend/src/lib/rhyme/pattern/slotEdit.ts` | `applySlotEdits` (all-or-nothing sequence over `applySlotEdit`) | `applySlotEdits` |
| `frontend/src/stores/rhymeMapStore.ts` | Overlay state and actions | `useRhymeMapStore`, `RhymeMapView`, `OpenMapView`, `MapResult`, `MapRange`, `mapResponseOf` |
| `frontend/src/stores/rhymePatternStore.ts` | `editAll(edits)` for "Use as slot" | `editAll` |
| `frontend/src/stores/uiStore.ts` | `openRhymeSidebar()` (open, never toggle closed) | `openRhymeSidebar` |
| `frontend/src/components/canvas/rhymeMap/useEditorRhymeMap.ts` | Editor hook: row span, open, paint, debounced re-run, Esc, close on unmount, sidebar clicks | `useEditorRhymeMap`, `EditorRhymeMap`, `MAP_RERUN_DEBOUNCE_MS`, `RHYME_SIDEBAR_ATTR` |
| `frontend/src/components/canvas/rhymeMap/RhymeMapStrip.tsx` | Legend and control strip (connected + pure view) | default, `RhymeMapStripView`, `MapStripActions`, `emptyMapMessage` |
| `frontend/src/components/canvas/rhymeMap/mapPalette.ts` | 24 theme-aware swatches and contrast maths | `mapSwatch`, `MapSwatch`, `MapTheme`, `MAP_THEME_TOKENS`, `EDITOR_MAP_THEME`, `MAP_PALETTE_SIZE`, `contrastRatio`, `parseRgb`, `overRgb` |
| `frontend/src/components/canvas/rhymeMap/cellPaint.ts` | Marks to swatches with focus dimming | `paintMarks`, `CellPaint`, `RowPaint` |
| `frontend/src/components/canvas/rhymeMap/selectionMenu.ts` | Selection menu entries | `selectionMenuItems`, `RHYME_MAP_ACTION_LABEL` |
| `frontend/src/components/wordBank/EditorBankMenu.tsx` | The selection menu, now a list of items (disabled items show their reason) | default, `EditorMenuItem` |
| `frontend/src/components/canvas/GridRow.tsx` | `paint` prop: fill and underline per cell (the selection still wins the background) | `GridRowProps.paint` |
| `frontend/src/components/canvas/InlineGridEditor.tsx` | Wiring: selection menu, shortcut, shift-click spans, Esc order, strip, paint | |
| `frontend/src/components/sidebar/RhymeSidebar.tsx` | `data-rhyme-sidebar` marker | |

Tests sit next to each module: range, cells, slot (through the real reducer), options, errors, keys, the
API with a mock adapter, the store with a mocked client and the real pattern store, the editAll action,
the palette contrast, paint, menu items, and the strip with `renderToStaticMarkup`.

## Invariants

- Map state lives only in `rhymeMapStore`. Nothing is written to the snippet except the editor's own
  save (flush) before each request, which is the same content the editor would save on close.
- Every request is preceded by a flush of the open editor, so the server maps what the user sees. A
  failed flush sends no request.
- A response is applied only if no newer request started and the map is still open (`requestSeq`).
- A cell is coloured only if its line's cells (syllable text and rests, in order) equal the response's
  `grid_line` cells, so a cell never gets the colour of a different syllable. Each cell has at most one
  colour (the first group wins; the server guarantees no overlap anyway).
- Server line indexes count only non-blank editor rows. The map range is whole rows with blank edge rows
  dropped, 1..16 lines, with at least one word.
- "Use as slot" is enabled only for groups on 2+ lines, and only when Pattern mode is ready on the same
  canvas and snippet with a session covering every member line. It changes the pattern slots through
  `applySlotEdit` only, all or nothing.
- Colours: `group.colour` indexes a 24-entry palette (out-of-range indexes wrap). In both themes the
  syllable text on every fill, dimmed or not, has a contrast of at least 4.5:1, and every underline has at
  least 3:1 against the background.
- The match fields go on the wire only when they are not the default. `match` is sent only for prefix,
  `prefix_mode` only for spelling. `min_score` is always sent.

## Decisions and assumptions

- **Re-run instead of close on edit.** The contract's editor entry says the overlay "closes on ... edit
  of the text" and also re-runs on edits. This branch follows the brief: edits re-run the map (600 ms)
  and only Esc, the close button or closing the editor close it.
- **Shortcut.** Ctrl/Cmd+Shift+M is taken by browsers: Chrome opens the profile menu, and Firefox
  toggles Responsive Design Mode. Neither may reach the page, so Alt+Shift+M is accepted too. The app
  has no other M chord, and neither key collides with Ctrl/Cmd+Shift+L/V/H/W/B, Alt+Shift+R/W, Ctrl+F or
  Ctrl+Z. Both keys are matched on `code`, because Option changes `key` on macOS.
- **The caret counts.** In the input, the shortcut maps the caret's line even without a selection. The
  context menu still needs a text selection; otherwise the browser's own menu shows.
- **Sidebar clicks keep the editor open while the map is on.** Otherwise the first click in the Pattern
  panel would save and close the editor, and the map with it.
- The response's `lines` are not shown. The editor's own rows are the display, and the response grid
  lines only guard against stale colouring.
