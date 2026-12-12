import { describe, it, expect } from 'vitest';
import { gridOf } from '@/lib/rhyme/pattern/fixtures';
import type { GridLine } from '@/types';
import { mapCellMarks, membersByLine } from './cells';
import type { EditorLines } from './range';
import { mgroup, mmember, mresponse } from './fixtures';

function editor(texts: string[]): EditorLines {
  return { texts, grids: texts.map((t) => (t.trim() === '' ? null : gridOf(t))) };
}

describe('mapCellMarks', () => {
  it('marks member cells on the editor rows of their server lines (blank rows skipped)', () => {
    const ed = editor(['cat on a mat', '', 'hat and bat']);
    const res = mresponse(0, ['cat on a mat', 'hat and bat'], [
      mgroup(0, [mmember(0, 0, 1, [0]), mmember(0, 3, 4, [3]), mmember(1, 0, 1, [0]), mmember(1, 2, 3, [2])]),
    ]);
    const { marks, staleRows } = mapCellMarks(res, ed);
    expect(staleRows).toEqual([]);
    expect([...marks.keys()]).toEqual([0, 2]);
    expect([...(marks.get(0) ?? new Map()).entries()]).toEqual([
      [0, { groupId: 'g0', colour: 0 }],
      [3, { groupId: 'g0', colour: 0 }],
    ]);
    expect([...(marks.get(2) ?? new Map()).keys()]).toEqual([0, 2]);
  });

  it('maps a range that starts later in the snippet', () => {
    const ed = editor(['x', 'y', 'red bed', 'fed']);
    const res = mresponse(2, ['red bed', 'fed'], [mgroup(3, [mmember(2, 1, 2, [1]), mmember(3, 0, 1, [0])])]);
    const { marks } = mapCellMarks(res, ed);
    expect(marks.get(2)?.get(1)).toEqual({ groupId: 'g3', colour: 3 });
    expect(marks.get(3)?.get(0)).toEqual({ groupId: 'g3', colour: 3 });
  });

  it('counts rest cells in cell_index', () => {
    const grid: GridLine = { cells: [{ syllable: 'go', stress: 1, word_index: 0 }, { rest: true }, { syllable: 'slow', stress: 1, word_index: 1 }], syllable_count: 2, raw_text: 'go _ slow' };
    const ed: EditorLines = { texts: ['go _ slow'], grids: [grid] };
    const res = { ...mresponse(0, ['go slow'], [mgroup(0, [mmember(0, 0, 1, [0]), mmember(0, 1, 2, [2])])]) };
    res.lines = [{ ...res.lines[0], grid_line: grid }];
    expect([...(mapCellMarks(res, ed).marks.get(0) ?? new Map()).keys()]).toEqual([0, 2]);
  });

  it('leaves out lines whose cells changed since the response (stale), and cells past the end', () => {
    const ed = editor(['cat sat', 'hat now changed']);
    const res = mresponse(0, ['cat sat', 'hat'], [mgroup(0, [mmember(0, 0, 1, [0]), mmember(0, 1, 2, [1, 9]), mmember(1, 0, 1, [0])])]);
    const { marks, staleRows } = mapCellMarks(res, ed);
    expect(staleRows).toEqual([1]);
    expect(marks.has(1)).toBe(false);
    expect([...(marks.get(0) ?? new Map()).keys()]).toEqual([0, 1]);
  });

  it('treats lines that no longer exist as stale', () => {
    const ed = editor(['cat']);
    const res = mresponse(0, ['cat', 'hat'], [mgroup(0, [mmember(0, 0, 1, [0]), mmember(1, 0, 1, [0])])]);
    const { marks, staleRows } = mapCellMarks(res, ed);
    expect(staleRows).toEqual([]);
    expect(mapCellMarks(res, ed).staleLines).toEqual([1]);
    expect(marks.get(0)?.get(0)).toEqual({ groupId: 'g0', colour: 0 });
  });

  it('keeps the first group on a cell claimed twice (the server never does this)', () => {
    const ed = editor(['cat hat']);
    const res = mresponse(0, ['cat hat'], [mgroup(0, [mmember(0, 0, 1, [0]), mmember(0, 1, 2, [1])]), mgroup(1, [mmember(0, 0, 1, [0]), mmember(0, 1, 2, [1])])]);
    expect(mapCellMarks(res, ed).marks.get(0)?.get(0)?.groupId).toBe('g0');
  });
});

describe('membersByLine', () => {
  it('groups members by line in reading order', () => {
    const g = mgroup(0, [mmember(0, 0, 1, [0], 'cat'), mmember(0, 3, 4, [3], 'mat'), mmember(2, 1, 2, [1], 'hat')]);
    expect(membersByLine(g).map(([line, ms]) => [line, ms.map((m) => m.text)])).toEqual([
      [0, ['cat', 'mat']],
      [2, ['hat']],
    ]);
  });
});
