import { describe, it, expect } from 'vitest';
import { gridOf } from '@/lib/rhyme/pattern/fixtures';
import type { GridLine } from '@/types';
import { lineIndexOfRow, mapRangeFor, rowOfLine, selectionRows, shiftClickRows } from './range';
import type { EditorLines } from './range';

/** Rows as the editor holds them: blank rows have no grid line; '_ _' is a rest-only line. */
function editor(texts: string[]): EditorLines {
  const grids: (GridLine | null)[] = texts.map((t) => {
    if (t.trim() === '') return null;
    if (/^[_\s]+$/.test(t)) return { cells: [{ rest: true }, { rest: true }], syllable_count: 0, raw_text: t };
    return gridOf(t);
  });
  return { texts, grids };
}

describe('row <-> server line index', () => {
  const ed = editor(['one two', '', 'three', '', '', 'four']);
  it('counts only non-blank rows', () => {
    expect([0, 1, 2, 3, 4, 5].map((r) => lineIndexOfRow(ed.texts, r))).toEqual([0, null, 1, null, null, 2]);
    expect([0, 1, 2, 3].map((l) => rowOfLine(ed.texts, l))).toEqual([0, 2, 5, null]);
    expect(lineIndexOfRow(ed.texts, -1)).toBeNull();
    expect(lineIndexOfRow(ed.texts, 6)).toBeNull();
  });
});

describe('selectionRows', () => {
  it('covers whole rows, in either drag direction', () => {
    expect(selectionRows({ kind: 'text', row: 3 })).toEqual({ rowStart: 3, rowEnd: 4 });
    expect(selectionRows({ kind: 'cells', row: 1 })).toEqual({ rowStart: 1, rowEnd: 2 });
    expect(selectionRows({ kind: 'rows', anchorRow: 4, focusRow: 1 })).toEqual({ rowStart: 1, rowEnd: 5 });
  });
});

describe('mapRangeFor (action enablement)', () => {
  it('allows a single line (internal rhymes) and does not open the pattern for it', () => {
    const ed = editor(['the cat sat on the mat', 'another']);
    expect(mapRangeFor({ kind: 'text', row: 0 }, ed)).toEqual({ ok: true, rows: { rowStart: 0, rowEnd: 1 }, range: { lineStart: 0, lineEnd: 1 }, patternRange: false });
  });

  it('extends a partial selection to whole lines and skips blank rows at the edges', () => {
    const ed = editor(['a b', '', 'c d', 'e f', '']);
    expect(mapRangeFor({ kind: 'rows', anchorRow: 4, focusRow: 1 }, ed)).toEqual({
      ok: true, rows: { rowStart: 1, rowEnd: 5 }, range: { lineStart: 1, lineEnd: 3 }, patternRange: true,
    });
  });

  it('needs a line with words; rest-only and blank rows do not count', () => {
    const ed = editor(['a b', '', '_ _', 'c']);
    expect(mapRangeFor({ kind: 'text', row: 1 }, ed)).toEqual({ ok: false, reason: 'no_lines' });
    expect(mapRangeFor({ kind: 'cells', row: 2 }, ed)).toEqual({ ok: false, reason: 'no_words' });
    // One wordy line plus a rest line: mappable, but not a pattern (needs 2 lines with words).
    expect(mapRangeFor({ kind: 'rows', anchorRow: 2, focusRow: 3 }, ed)).toMatchObject({ ok: true, range: { lineStart: 1, lineEnd: 3 }, patternRange: false });
  });

  it('caps the range at 16 lines', () => {
    const texts = Array.from({ length: 17 }, (_, i) => `w${i}`);
    const ed = editor(texts);
    expect(mapRangeFor({ kind: 'rows', anchorRow: 0, focusRow: 16 }, ed)).toEqual({ ok: false, reason: 'too_many_lines' });
    expect(mapRangeFor({ kind: 'rows', anchorRow: 0, focusRow: 15 }, ed)).toMatchObject({ ok: true, range: { lineStart: 0, lineEnd: 16 } });
  });

  it('counts a row without a grid line yet (before syllabify) as having words if it has text', () => {
    const ed: EditorLines = { texts: ['fresh words', 'more'], grids: [null, null] };
    expect(mapRangeFor({ kind: 'rows', anchorRow: 0, focusRow: 1 }, ed)).toMatchObject({ ok: true, patternRange: true });
  });

  it('refuses rows outside the editor', () => {
    const ed = editor(['a']);
    expect(mapRangeFor({ kind: 'cells', row: 5 }, ed)).toEqual({ ok: false, reason: 'no_lines' });
  });
});

describe('shiftClickRows', () => {
  it('starts a row span from a cell selection on another row', () => {
    expect(shiftClickRows({ cellRow: 1, span: null }, 3)).toEqual({ anchorRow: 1, focusRow: 3 });
  });
  it('moves the focus of an existing span', () => {
    expect(shiftClickRows({ cellRow: null, span: { anchorRow: 2, focusRow: 4 } }, 0)).toEqual({ anchorRow: 2, focusRow: 0 });
  });
  it('leaves same-row shift-clicks and clicks without an anchor to the cell selection', () => {
    expect(shiftClickRows({ cellRow: 2, span: null }, 2)).toBeNull();
    expect(shiftClickRows({ cellRow: null, span: null }, 2)).toBeNull();
  });
});
