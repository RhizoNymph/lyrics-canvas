/**
 * Grid cells to colour: each member syllable's `cell_index` on the editor row of its server line. A line
 * whose cells no longer match the response (edited since; the debounced re-run will replace the map) is
 * left uncoloured rather than colouring the wrong syllables.
 */
import type { GridCell, GridLine } from '@/types';
import type { MapGroup, MapMember, RhymeMapResponse } from '@/types/rhymeMap';
import { rowOfLine } from './range';
import type { EditorLines } from './range';

export interface CellMark {
  readonly groupId: string;
  /** Palette index (`group.colour`). */
  readonly colour: number;
}

/** Editor row -> cell index -> mark. */
export type RowMarks = ReadonlyMap<number, ReadonlyMap<number, CellMark>>;

export interface MapCells {
  readonly marks: RowMarks;
  /** Editor rows whose cells changed since the response. */
  readonly staleRows: readonly number[];
  /** Server lines of the response with no editor row any more. */
  readonly staleLines: readonly number[];
}

const cellKey = (cell: GridCell) => (cell.rest ? '\u0000rest' : (cell.syllable ?? ''));

function sameCells(a: GridLine, b: GridLine): boolean {
  return a.cells.length === b.cells.length && a.cells.every((cell, i) => cellKey(cell) === cellKey(b.cells[i]));
}

export function mapCellMarks(response: RhymeMapResponse, lines: EditorLines): MapCells {
  const rowByLine = new Map<number, number>();
  const staleRows: number[] = [];
  const staleLines: number[] = [];
  for (const line of response.lines) {
    const row = rowOfLine(lines.texts, line.line_index);
    if (row === null) {
      staleLines.push(line.line_index);
      continue;
    }
    const grid = lines.grids[row] ?? null;
    if (grid === null || !sameCells(grid, line.grid_line)) {
      staleRows.push(row);
      continue;
    }
    rowByLine.set(line.line_index, row);
  }

  const marks = new Map<number, Map<number, CellMark>>();
  for (const group of response.groups) {
    for (const member of group.members) {
      const row = rowByLine.get(member.line_index);
      if (row === undefined) continue;
      const cellCount = lines.grids[row]?.cells.length ?? 0;
      let rowMarks = marks.get(row);
      for (const syllable of member.syllables) {
        if (syllable.cell_index < 0 || syllable.cell_index >= cellCount) continue;
        if (rowMarks === undefined) {
          rowMarks = new Map();
          marks.set(row, rowMarks);
        }
        if (!rowMarks.has(syllable.cell_index)) rowMarks.set(syllable.cell_index, { groupId: group.id, colour: group.colour });
      }
    }
  }
  return { marks, staleRows, staleLines };
}

/** A group's members per server line, lines ascending, members in reading order. */
export function membersByLine(group: MapGroup): Array<[number, MapMember[]]> {
  const out = new Map<number, MapMember[]>();
  for (const member of group.members) {
    const list = out.get(member.line_index) ?? [];
    list.push(member);
    out.set(member.line_index, list);
  }
  return [...out.entries()].sort((a, b) => a[0] - b[0]).map(([line, ms]) => [line, [...ms].sort((a, b) => a.word_start - b.word_start)]);
}
