/**
 * Which lines "Rhymes in these lines" maps. The editor's rows include blank rows; the server's line indexes
 * count only non-blank rows (the grid's lines, `split_lines` on the backend). A selection always extends to
 * whole rows (a partial selection counts as the whole line), and a single line is allowed (internal rhymes).
 */
import type { GridLine } from '@/types';
import { lineWordCount } from '@/lib/rhyme/anchorRange';
import type { LineRange } from '@/lib/rhyme/pattern/types';
import { MAP_MAX_LINES } from '@/types/rhymeMap';
import { PATTERN_MIN_LINES } from '@/types/rhymePattern';

/** The editor's rows: text per row, and the row's grid line (null for blank rows or before syllabify). */
export interface EditorLines {
  readonly texts: readonly string[];
  readonly grids: readonly (GridLine | null)[];
}

/** Where the user's selection is. `text`: in the active row's input; `cells`: a cell chunk; `rows`: shift-click across rows. */
export type MapSelection =
  | { readonly kind: 'text'; readonly row: number }
  | { readonly kind: 'cells'; readonly row: number }
  | { readonly kind: 'rows'; readonly anchorRow: number; readonly focusRow: number };

/** Rows `[rowStart, rowEnd)`. */
export interface RowRange {
  readonly rowStart: number;
  readonly rowEnd: number;
}

export interface RowSpan {
  readonly anchorRow: number;
  readonly focusRow: number;
}

export type MapRangeProblem = 'no_lines' | 'no_words' | 'too_many_lines';

export type MapRangeCheck =
  | {
      readonly ok: true;
      readonly rows: RowRange;
      /** Server lines. */
      readonly range: LineRange;
      /** 2+ lines with words: the rhyme sidebar opens in Pattern mode on the same range. */
      readonly patternRange: boolean;
    }
  | { readonly ok: false; readonly reason: MapRangeProblem };

const isBlank = (text: string) => text.trim() === '';

/** The server line index of an editor row, or null for a blank row or one outside the editor. */
export function lineIndexOfRow(texts: readonly string[], row: number): number | null {
  if (!Number.isInteger(row) || row < 0 || row >= texts.length || isBlank(texts[row])) return null;
  let index = 0;
  for (let i = 0; i < row; i++) if (!isBlank(texts[i])) index++;
  return index;
}

/** The editor row holding server line `line`, or null. */
export function rowOfLine(texts: readonly string[], line: number): number | null {
  let index = 0;
  for (let row = 0; row < texts.length; row++) {
    if (isBlank(texts[row])) continue;
    if (index === line) return row;
    index++;
  }
  return null;
}

export function selectionRows(selection: MapSelection): RowRange {
  if (selection.kind !== 'rows') return { rowStart: selection.row, rowEnd: selection.row + 1 };
  return { rowStart: Math.min(selection.anchorRow, selection.focusRow), rowEnd: Math.max(selection.anchorRow, selection.focusRow) + 1 };
}

/** A row has words when its grid line has a word cell; a non-blank row not yet syllabified counts by its text. */
function rowHasWords(lines: EditorLines, row: number): boolean {
  const grid = lines.grids[row] ?? null;
  if (grid === null) return !isBlank(lines.texts[row] ?? '') && /[^_\s]/.test(lines.texts[row]);
  return lineWordCount(grid) > 0;
}

/** The server range a selection maps, or why the action is disabled. */
export function mapRangeFor(selection: MapSelection, lines: EditorLines): MapRangeCheck {
  const rows = selectionRows(selection);
  const nonBlank: number[] = [];
  for (let row = Math.max(0, rows.rowStart); row < Math.min(rows.rowEnd, lines.texts.length); row++) {
    if (!isBlank(lines.texts[row])) nonBlank.push(row);
  }
  if (nonBlank.length === 0) return { ok: false, reason: 'no_lines' };
  if (nonBlank.length > MAP_MAX_LINES) return { ok: false, reason: 'too_many_lines' };
  const wordy = nonBlank.filter((row) => rowHasWords(lines, row)).length;
  if (wordy === 0) return { ok: false, reason: 'no_words' };
  const first = lineIndexOfRow(lines.texts, nonBlank[0]);
  if (first === null) return { ok: false, reason: 'no_lines' };
  return {
    ok: true,
    rows,
    range: { lineStart: first, lineEnd: first + nonBlank.length },
    patternRange: wordy >= PATTERN_MIN_LINES,
  };
}

export function describeMapRangeProblem(reason: MapRangeProblem): string {
  switch (reason) {
    case 'no_lines':
      return 'Select a line with text.';
    case 'no_words':
      return 'Those lines have no words.';
    case 'too_many_lines':
      return `At most ${MAP_MAX_LINES} lines.`;
  }
}

/**
 * Shift-click on a cell: a span of whole rows from the cell selection's row (or the span's anchor) to the
 * clicked row; null when the click stays on the cell selection's row or nothing anchors it (plain cell select).
 */
export function shiftClickRows(current: { readonly cellRow: number | null; readonly span: RowSpan | null }, row: number): RowSpan | null {
  if (current.span !== null) return { anchorRow: current.span.anchorRow, focusRow: row };
  if (current.cellRow === null || current.cellRow === row) return null;
  return { anchorRow: current.cellRow, focusRow: row };
}
