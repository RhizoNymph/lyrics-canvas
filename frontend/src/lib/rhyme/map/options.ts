/**
 * The map overlay's controls and the request they produce. Strength is a band edge: near 0.75, strong
 * 0.85, perfect 0.95 (the shared band edges) sent as `min_score`. Match fields are sent only when they
 * differ from the server default (contract §7.9); `prefix_mode` only matters in prefix mode.
 */
import { BAND_MIN_SCORE } from '@/lib/rhyme/order';
import { DEFAULT_MATCH, DEFAULT_PREFIX_MODE } from '@/types/rhyme';
import type { MatchKind, PrefixMode } from '@/types/rhyme';
import type { MapBand, RhymeMapRequest } from '@/types/rhymeMap';

export type MapStrength = MapBand;

/** Weakest first, as the control shows them. */
export const MAP_STRENGTHS: readonly MapStrength[] = ['near', 'strong', 'perfect'];
export const STRENGTH_MIN_SCORE: Readonly<Record<MapStrength, number>> = BAND_MIN_SCORE;

export interface MapOptions {
  readonly match: MatchKind;
  readonly prefixMode: PrefixMode;
  readonly strength: MapStrength;
}

export const DEFAULT_MAP_OPTIONS: MapOptions = Object.freeze({ match: DEFAULT_MATCH, prefixMode: DEFAULT_PREFIX_MODE, strength: 'near' });

/** The server lines `[lineStart, lineEnd)` of one snippet on one canvas. */
export interface MapTarget {
  readonly canvasId: string;
  readonly snippetId: string;
  readonly lineStart: number;
  /** Exclusive. */
  readonly lineEnd: number;
}

export function buildMapRequest(target: MapTarget, options: MapOptions): RhymeMapRequest {
  const req: RhymeMapRequest = {
    canvas_id: target.canvasId,
    snippet_id: target.snippetId,
    line_start: target.lineStart,
    line_end: target.lineEnd,
    min_score: STRENGTH_MIN_SCORE[options.strength],
  };
  if (options.match !== DEFAULT_MATCH) {
    req.match = options.match;
    if (options.prefixMode !== DEFAULT_PREFIX_MODE) req.prefix_mode = options.prefixMode;
  }
  return req;
}
