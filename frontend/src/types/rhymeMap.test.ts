import { describe, expect, expectTypeOf, it } from 'vitest';
import type { MatchEcho, MatchKind, MatchOptions, PrefixMode, RhymeCandidate, RhymeSuggestRequest, RhymeSuggestResponse } from './rhyme';
import {
  DEFAULT_MATCH,
  DEFAULT_PREFIX_LETTERS,
  DEFAULT_PREFIX_MODE,
  MATCH_KINDS,
  MAX_PREFIX_LETTERS,
  MIN_PREFIX_LETTERS,
  PREFIX_MODES,
} from './rhyme';
import type { PatternSet, PatternSuggestRequest, PatternSuggestResponse } from './rhymePattern';
import { PATTERN_MAX_SET_LIMIT, PATTERN_SET_LIMIT } from './rhymePattern';
import type { MapBand, MapGroup, RhymeMapRequest, RhymeMapResponse } from './rhymeMap';
import { MAP_MAX_GROUPS, MAP_MAX_LINES, MAP_MIN_LINES, MAP_MIN_SCORE, isRhymeMapErrorBody } from './rhymeMap';
import type { BankRhymeMatch, BankRhymesBody, BankRhymesResponse } from './wordBank';

describe('match option wire types', () => {
  it('match kinds and prefix modes mirror the server literals and defaults', () => {
    expect(MATCH_KINDS).toEqual(['rhyme', 'prefix']);
    expect(PREFIX_MODES).toEqual(['sound', 'spelling']);
    expect(DEFAULT_MATCH).toBe('rhyme');
    expect(DEFAULT_PREFIX_MODE).toBe('sound');
    expect([MIN_PREFIX_LETTERS, DEFAULT_PREFIX_LETTERS, MAX_PREFIX_LETTERS]).toEqual([2, 3, 8]);
    expectTypeOf<MatchKind>().toEqualTypeOf<'rhyme' | 'prefix'>();
    expectTypeOf<PrefixMode>().toEqualTypeOf<'sound' | 'spelling'>();
  });

  it('every request that takes match options extends MatchOptions', () => {
    expectTypeOf<RhymeSuggestRequest>().toMatchTypeOf<MatchOptions>();
    expectTypeOf<PatternSuggestRequest>().toMatchTypeOf<MatchOptions>();
    expectTypeOf<BankRhymesBody>().toMatchTypeOf<MatchOptions>();
    expectTypeOf<RhymeMapRequest>().toMatchTypeOf<MatchOptions>();
    const body: BankRhymesBody = { text: 'con', min_score: 0.5, match: 'prefix', prefix_mode: 'spelling', min_prefix_letters: 4 };
    expect(body.match).toBe('prefix');
  });

  it('responses echo match options, which may be absent (server defaults)', () => {
    expectTypeOf<RhymeSuggestResponse>().toMatchTypeOf<MatchEcho>();
    expectTypeOf<PatternSuggestResponse>().toMatchTypeOf<MatchEcho>();
    expectTypeOf<BankRhymesResponse>().toMatchTypeOf<MatchEcho>();
    const legacy: RhymeSuggestResponse = { anchors: [], candidates: [], total: 0, elapsed_ms: 1 };
    expect(legacy.match ?? DEFAULT_MATCH).toBe('rhyme');
  });

  it('candidates carry optional prefix_letters', () => {
    expectTypeOf<RhymeCandidate['prefix_letters']>().toEqualTypeOf<number | null | undefined>();
    expectTypeOf<BankRhymeMatch['prefix_letters']>().toEqualTypeOf<number | null | undefined>();
  });
});

describe('ranked sets wire types', () => {
  it('set limits mirror the server', () => {
    expect(PATTERN_SET_LIMIT).toBe(20);
    expect(PATTERN_MAX_SET_LIMIT).toBe(50);
    expectTypeOf<PatternSuggestRequest['sets']>().toEqualTypeOf<boolean | undefined>();
    expectTypeOf<PatternSuggestResponse['sets']>().toEqualTypeOf<PatternSet[] | undefined>();
  });

  it('a decoded server set type-checks', () => {
    const set: PatternSet = { picks: [], score: 0.9, weakest: 0.9, mean: 0.9, fits: 0, band: 'strong', similarity: null };
    expect(set.band).toBe('strong');
  });
});

describe('rhyme map wire types', () => {
  it('constants mirror backend/app/schemas/rhyme_map.py', () => {
    expect([MAP_MIN_LINES, MAP_MAX_LINES, MAP_MAX_GROUPS, MAP_MIN_SCORE]).toEqual([1, 16, 24, 0.75]);
    expectTypeOf<MapBand>().toEqualTypeOf<'perfect' | 'strong' | 'near'>();
  });

  it('a server response decodes into the types', () => {
    const wire = JSON.parse(
      JSON.stringify({
        lines: [
          {
            line_index: 0,
            text: 'cat in a hat',
            words: [{ word_index: 0, text: 'cat', syllable_count: 1, stress: '1' }],
            grid_line: { cells: [], syllable_count: 4, raw_text: 'cat in a hat' },
          },
        ],
        groups: [
          {
            id: 'g0',
            colour: 0,
            label: 'AE-T',
            members: [
              { line_index: 0, word_start: 0, word_end: 1, text: 'cat', syllables: [{ cell_index: 0, word_index: 0, syllable_index: 0 }], prefix_letters: null },
              { line_index: 0, word_start: 3, word_end: 4, text: 'hat', syllables: [{ cell_index: 3, word_index: 3, syllable_index: 0 }] },
            ],
            cohesion: 1,
            band: 'perfect',
            syllable_count: 1,
            lines_covered: 1,
          },
        ],
        match: 'rhyme',
        prefix_mode: 'sound',
        elapsed_ms: 3.2,
      }),
    ) as RhymeMapResponse;
    const group: MapGroup = wire.groups[0];
    expect(group.members.map((m) => m.text)).toEqual(['cat', 'hat']);
    expect(group.members[1].prefix_letters ?? null).toBeNull();
  });

  it('recognises the map_range_invalid error body', () => {
    expect(isRhymeMapErrorBody({ error: 'map_range_invalid', message: 'x' })).toBe(true);
    expect(isRhymeMapErrorBody({ error: 'pattern_range_invalid', message: 'x' })).toBe(false);
    expect(isRhymeMapErrorBody('map_range_invalid')).toBe(false);
    expect(isRhymeMapErrorBody(null)).toBe(false);
  });
});
