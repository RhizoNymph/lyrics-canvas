/**
 * TypeScript mirrors of the rhyme-map API (POST /api/nlp/rhyme-map). Keep field names identical to the
 * pydantic models in backend/app/schemas/rhyme_map.py. See docs/features/rhyme_map.md.
 */
import type { RhymeBand } from '@/lib/rhyme/order';
import type { DialectMap, MatchKind, MatchOptions, PrefixMode, ScoreWeights } from './rhyme';
import type { PatternLine, SpanRef } from './rhymePattern';

/** 1..16 lines per map range (a single line maps internal rhymes). */
export const MAP_MIN_LINES = 1;
export const MAP_MAX_LINES = 16;
/** At most 24 groups; `colour` is 0..23. */
export const MAP_MAX_GROUPS = 24;
export const MAP_MIN_SCORE = 0.75;
export const MAP_MIN_SCORE_FLOOR = 0.3;

/** Map groups are never loose. */
export type MapBand = Exclude<RhymeBand, 'loose'>;

export interface RhymeMapRequest extends MatchOptions {
  canvas_id: string;
  snippet_id: string;
  line_start: number;
  /** Exclusive. */
  line_end: number;
  /** 0.3..1.0 (rhyme and sound prefix); omitted = 0.75. Spelling uses `min_prefix_letters`. */
  min_score?: number;
  weights?: ScoreWeights | null;
  dialect?: DialectMap | null;
}

/** One grid syllable cell to colour. */
export interface MapSyllableRef {
  /** Index into that line's `grid_line.cells` (rest cells count). */
  cell_index: number;
  /** Words only (rests excluded), as `PatternWord.word_index`. */
  word_index: number;
  /** Within the word. */
  syllable_index: number;
}

export interface MapMember extends SpanRef {
  text: string;
  /** The cells to colour, left to right (at least one). */
  syllables: MapSyllableRef[];
  /** Spelling mode: shared leading letters; null otherwise. */
  prefix_letters?: number | null;
}

export interface MapGroup {
  /** "g0", "g1", ... in response order. */
  id: string;
  /** 0..23 = position in response order; index into the overlay palette. */
  colour: number;
  /** Rhyme: rhyme key of the medoid joined by "-"; sound: first syllables; spelling: shared letters. */
  label: string;
  /** Reading order (line, then word_start); at least 2. */
  members: MapMember[];
  /** Mean pairwise score. */
  cohesion: number;
  band: MapBand;
  /** Syllables coloured per member (max over members). */
  syllable_count: number;
  /** Distinct line_index among members. */
  lines_covered: number;
}

export interface RhymeMapResponse {
  lines: PatternLine[];
  groups: MapGroup[];
  match: MatchKind;
  prefix_mode: PrefixMode;
  elapsed_ms: number;
}

export type RhymeMapErrorCode = 'map_range_invalid';

/** 422 `detail` for a range of 0 or more than 16 lines, or with no line with words. */
export interface RhymeMapErrorBody {
  error: RhymeMapErrorCode;
  message: string;
}

/** True when a 422 `detail` is the typed rhyme-map error body. */
export function isRhymeMapErrorBody(detail: unknown): detail is RhymeMapErrorBody {
  if (typeof detail !== 'object' || detail === null) return false;
  const d = detail as Record<string, unknown>;
  return d.error === 'map_range_invalid' && typeof d.message === 'string';
}
