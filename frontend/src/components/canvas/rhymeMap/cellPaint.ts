/**
 * Map marks to what GridRow paints: the group's swatch, dimmed when another group's chip is focused.
 */
import type { RowMarks } from '@/lib/rhyme/map';
import { mapSwatch } from './mapPalette';
import type { MapSwatch, MapTheme } from './mapPalette';

/** One painted cell: background fill and underline. */
export type CellPaint = MapSwatch;

export type RowPaint = ReadonlyMap<number, ReadonlyMap<number, CellPaint>>;

export function paintMarks(marks: RowMarks, focusedGroupId: string | null, theme: MapTheme): RowPaint {
  const out = new Map<number, Map<number, CellPaint>>();
  for (const [row, cells] of marks) {
    const painted = new Map<number, CellPaint>();
    for (const [cell, mark] of cells) {
      painted.set(cell, mapSwatch(mark.colour, theme, focusedGroupId !== null && mark.groupId !== focusedGroupId));
    }
    out.set(row, painted);
  }
  return out;
}
