/** Test fixtures for the rhyme map: wire-shaped groups, members and responses. */
import { pline } from '@/lib/rhyme/pattern/fixtures';
import type { MapGroup, MapMember, RhymeMapResponse } from '@/types/rhymeMap';

/** A member on `line`, words `[start, end)`, colouring `cells` (word/syllable indexes are not checked by the client). */
export function mmember(line: number, start: number, end: number, cells: number[], text = `w${line}.${start}`): MapMember {
  return {
    line_index: line,
    word_start: start,
    word_end: end,
    text,
    syllables: cells.map((c, i) => ({ cell_index: c, word_index: start, syllable_index: i })),
  };
}

export function mgroup(index: number, members: MapMember[], over: Partial<MapGroup> = {}): MapGroup {
  return {
    id: `g${index}`,
    colour: index,
    label: `L${index}`,
    members,
    cohesion: 0.9,
    band: 'strong',
    syllable_count: 1,
    lines_covered: new Set(members.map((m) => m.line_index)).size,
    ...over,
  };
}

/** A response over lines `texts` starting at `lineStart` (one cell per word, as `pline`). */
export function mresponse(lineStart: number, texts: string[], groups: MapGroup[], over: Partial<RhymeMapResponse> = {}): RhymeMapResponse {
  return {
    lines: texts.map((t, i) => pline(lineStart + i, t)),
    groups,
    match: 'rhyme',
    prefix_mode: 'sound',
    elapsed_ms: 3,
    ...over,
  };
}
