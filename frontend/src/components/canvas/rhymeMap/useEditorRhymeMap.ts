/**
 * The inline editor's side of the rhyme map: the shift-click row span, opening the map from a selection,
 * painting cells from the map store, the debounced (600 ms) re-run on edits while open, Esc, and closing
 * the map when the editor goes away. The map state itself lives in `rhymeMapStore`, never in the snippet.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { gridLineForRow } from '../editorState';
import type { EditorRowsState } from '../editorState';
import { useRhymeMapStore, mapResponseOf } from '@/stores/rhymeMapStore';
import type { MapRange } from '@/stores/rhymeMapStore';
import { describeMapRangeProblem, mapCellMarks, mapRangeFor, shiftClickRows } from '@/lib/rhyme/map';
import type { EditorLines, MapRangeCheck, MapSelection, RowSpan } from '@/lib/rhyme/map';
import { paintMarks } from './cellPaint';
import type { CellPaint } from './cellPaint';
import { EDITOR_MAP_THEME } from './mapPalette';

export const MAP_RERUN_DEBOUNCE_MS = 600;

/** Clicks in the rhyme sidebar keep the editor (and its map) open while the map is on. */
export const RHYME_SIDEBAR_ATTR = 'data-rhyme-sidebar';

export interface EditorRhymeMap {
  readonly rowSpan: RowSpan | null;
  readonly isOpen: boolean;
  inSpan(row: number): boolean;
  clearSpan(): void;
  /** Shift-click on a cell: true when it became (or moved) a row span instead of a cell selection. */
  shiftClick(row: number, cellRow: number | null): boolean;
  check(selection: MapSelection): MapRangeCheck;
  /** Open the map on the selection's lines; returns why it cannot, or null. */
  openFrom(selection: MapSelection): string | null;
  openRange(range: MapRange): void;
  paintFor(row: number): ReadonlyMap<number, CellPaint> | undefined;
  /** Esc: close the map if open here. True when it did. */
  escape(): boolean;
  /** Whether a click outside the editor should leave it open. */
  keepsOpen(target: Element | null): boolean;
}

export function useEditorRhymeMap(snippetId: string, rows: EditorRowsState): EditorRhymeMap {
  const [rowSpan, setRowSpan] = useState<RowSpan | null>(null);
  const view = useRhymeMapStore((s) => s.view);
  const isOpen = view.kind === 'open' && view.target.snippetId === snippetId;
  const { lines: texts, gridData } = rows;
  const lines: EditorLines = useMemo(() => {
    const state = { ...rows, lines: texts, gridData };
    return { texts, grids: texts.map((_, row) => gridLineForRow(state, row)) };
    // Only the text and the grid matter (not the active row or caret).
  }, [texts, gridData]);
  const linesRef = useRef(lines);
  linesRef.current = lines;

  const response = isOpen ? mapResponseOf(view.result) : null;
  const focused = isOpen ? view.focusedGroupId : null;
  const paint = useMemo(() => (response === null ? null : paintMarks(mapCellMarks(response, lines).marks, focused, EDITOR_MAP_THEME)), [response, lines, focused]);

  // Edits while open: map the same rows again once typing settles.
  useEffect(() => {
    const v = useRhymeMapStore.getState().view;
    if (v.kind !== 'open' || v.target.snippetId !== snippetId) return;
    const id = setTimeout(() => {
      const cur = useRhymeMapStore.getState().view;
      if (cur.kind !== 'open' || cur.target.snippetId !== snippetId) return;
      const { rowStart, rowEnd } = cur.rows;
      useRhymeMapStore.getState().rerun(mapRangeFor({ kind: 'rows', anchorRow: rowStart, focusRow: Math.max(rowStart, rowEnd - 1) }, linesRef.current));
    }, MAP_RERUN_DEBOUNCE_MS);
    return () => clearTimeout(id);
  }, [texts, gridData, snippetId]);

  // The map belongs to this editor: closing the editor closes it.
  useEffect(
    () => () => {
      const v = useRhymeMapStore.getState().view;
      if (v.kind === 'open' && v.target.snippetId === snippetId) useRhymeMapStore.getState().close();
    },
    [snippetId],
  );

  const check = useCallback((selection: MapSelection) => mapRangeFor(selection, linesRef.current), []);
  const openRange = useCallback((range: MapRange) => useRhymeMapStore.getState().open(snippetId, range), [snippetId]);

  return {
    rowSpan,
    isOpen,
    inSpan: (row) => rowSpan !== null && row >= Math.min(rowSpan.anchorRow, rowSpan.focusRow) && row <= Math.max(rowSpan.anchorRow, rowSpan.focusRow),
    clearSpan: () => setRowSpan(null),
    shiftClick: (row, cellRow) => {
      const span = shiftClickRows({ cellRow, span: rowSpan }, row);
      if (span === null) return false;
      setRowSpan(span);
      return true;
    },
    check,
    openFrom: (selection) => {
      const range = check(selection);
      if (!range.ok) return describeMapRangeProblem(range.reason);
      openRange(range);
      return null;
    },
    openRange,
    paintFor: (row) => paint?.get(row),
    escape: () => {
      if (!isOpen) return false;
      useRhymeMapStore.getState().close();
      return true;
    },
    keepsOpen: (target) => isOpen && target?.closest(`[${RHYME_SIDEBAR_ATTR}]`) != null,
  };
}
