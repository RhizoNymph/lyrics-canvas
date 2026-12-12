import { describe, it, expect } from 'vitest';
import { paintMarks } from './cellPaint';
import { mapSwatch } from './mapPalette';

const marks = new Map([
  [0, new Map([[1, { groupId: 'g0', colour: 0 }], [3, { groupId: 'g2', colour: 2 }]])],
  [2, new Map([[0, { groupId: 'g0', colour: 0 }]])],
]);

describe('paintMarks', () => {
  it('paints each cell with its group colour', () => {
    const paint = paintMarks(marks, null, 'dark');
    expect(paint.get(0)?.get(1)).toEqual(mapSwatch(0, 'dark'));
    expect(paint.get(0)?.get(3)).toEqual(mapSwatch(2, 'dark'));
    expect(paint.get(2)?.get(0)).toEqual(mapSwatch(0, 'dark'));
    expect(paint.get(1)).toBeUndefined();
  });

  it('dims every group but the focused one', () => {
    const paint = paintMarks(marks, 'g2', 'dark');
    expect(paint.get(0)?.get(1)).toEqual(mapSwatch(0, 'dark', true));
    expect(paint.get(0)?.get(3)).toEqual(mapSwatch(2, 'dark', false));
  });
});
