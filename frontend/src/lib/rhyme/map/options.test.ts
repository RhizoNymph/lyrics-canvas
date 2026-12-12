import { describe, it, expect } from 'vitest';
import { DEFAULT_MAP_OPTIONS, STRENGTH_MIN_SCORE, buildMapRequest, MAP_STRENGTHS } from './options';

const target = { canvasId: 'c1', snippetId: 'sn', lineStart: 2, lineEnd: 5 };

describe('map options', () => {
  it('maps the strength threshold to min_score (near 0.75 / strong 0.85 / perfect 0.95)', () => {
    expect(MAP_STRENGTHS).toEqual(['near', 'strong', 'perfect']);
    expect(STRENGTH_MIN_SCORE).toEqual({ near: 0.75, strong: 0.85, perfect: 0.95 });
    expect(DEFAULT_MAP_OPTIONS).toEqual({ match: 'rhyme', prefixMode: 'sound', strength: 'near' });
  });

  it('sends rhyme requests without match fields', () => {
    expect(buildMapRequest(target, DEFAULT_MAP_OPTIONS)).toEqual({ canvas_id: 'c1', snippet_id: 'sn', line_start: 2, line_end: 5, min_score: 0.75 });
  });

  it('ignores the prefix mode in rhyme mode', () => {
    const req = buildMapRequest(target, { match: 'rhyme', prefixMode: 'spelling', strength: 'perfect' });
    expect(req).toEqual({ canvas_id: 'c1', snippet_id: 'sn', line_start: 2, line_end: 5, min_score: 0.95 });
  });

  it('sends match only for prefix, prefix_mode only for spelling', () => {
    expect(buildMapRequest(target, { match: 'prefix', prefixMode: 'sound', strength: 'strong' })).toEqual({
      canvas_id: 'c1', snippet_id: 'sn', line_start: 2, line_end: 5, min_score: 0.85, match: 'prefix',
    });
    expect(buildMapRequest(target, { match: 'prefix', prefixMode: 'spelling', strength: 'near' })).toEqual({
      canvas_id: 'c1', snippet_id: 'sn', line_start: 2, line_end: 5, min_score: 0.75, match: 'prefix', prefix_mode: 'spelling',
    });
  });
});
