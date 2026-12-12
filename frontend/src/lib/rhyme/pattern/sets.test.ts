import { describe, it, expect } from 'vitest';
import { buildSuggestRequest } from './request';
import type { PatternParams } from './request';
import { appendLineMatches, appendSlotPage, dismissFromResults, firstPageResults } from './results';
import { isTraySet, picksFromSet, setTexts, setsOf } from './sets';
import { EMPTY_PICKS, togglePick } from './tray';
import type { PatternSession, SlotEditState } from './types';
import type { PatternSet, PatternSuggestResponse } from '@/types/rhymePattern';
import { pcand, phit, pmatch, pslot } from './fixtures';

const session: PatternSession = { canvasId: 'c1', snippetId: 'sn', lineStart: 0, lineEnd: 2 };
const edit: SlotEditState = {
  lines: [{ line: 0, wordCount: 5 }, { line: 1, wordCount: 5 }],
  slots: [
    { id: 's0', on: true, members: [{ line: 0, start: 0, end: 1 }, { line: 1, start: 0, end: 1 }] },
    { id: 's1', on: true, members: [{ line: 0, start: 4, end: 5 }, { line: 1, start: 4, end: 5 }] },
  ],
  nextUserId: 0,
};
const params: PatternParams = { minScore: 0.5, sources: ['dictionary'], includeRare: false, tagFilter: null, excludeIds: [] };

function pset(picks: Array<[string, string, string]>, score = 0.9, over: Partial<PatternSet> = {}): PatternSet {
  return {
    picks: picks.map(([slotId, id, text]) => ({ slot_id: slotId, candidate: pcand(id, text, score) })),
    score,
    weakest: score,
    mean: score,
    fits: picks.length,
    band: 'strong',
    similarity: null,
    ...over,
  };
}

function response(over: Partial<PatternSuggestResponse> = {}): PatternSuggestResponse {
  return {
    slots: [
      { slot: pslot('s0', [[0, 0, 1], [1, 0, 1]]), candidates: [pcand('dict:a', 'ready', 0.9)], total: 40 },
      { slot: pslot('s1', [[0, 4, 5], [1, 4, 5]]), candidates: [pcand('dict:c', 'strong', 0.8)], total: 1 },
    ],
    line_matches: [pmatch('note:n:0:0', 'ready and strong', [phit('s0', 0, 1, 'ready')])],
    line_match_total: 1,
    elapsed_ms: 1,
    ...over,
  };
}

describe('buildSuggestRequest match fields', () => {
  it('sends no match fields in rhyme (absent or explicit)', () => {
    const req = buildSuggestRequest(session, edit, { ...params, match: { match: 'rhyme', prefixMode: 'spelling' } }, { kind: 'first' });
    expect(req).not.toHaveProperty('match');
    expect(req).not.toHaveProperty('prefix_mode');
    expect(buildSuggestRequest(session, edit, params, { kind: 'first' })).not.toHaveProperty('match');
  });

  it('sends match for sound prefix, plus prefix_mode for spelling', () => {
    const sound = buildSuggestRequest(session, edit, { ...params, match: { match: 'prefix', prefixMode: 'sound' } }, { kind: 'first' });
    expect(sound).toMatchObject({ match: 'prefix' });
    expect(sound).not.toHaveProperty('prefix_mode');
    const spelling = buildSuggestRequest(session, edit, { ...params, match: { match: 'prefix', prefixMode: 'spelling' } }, { kind: 'first' });
    expect(spelling).toMatchObject({ match: 'prefix', prefix_mode: 'spelling' });
    expect(spelling).not.toHaveProperty('min_prefix_letters');
  });

  it('keeps the match on later pages', () => {
    const p = { ...params, match: { match: 'prefix', prefixMode: 'spelling' } as const };
    expect(buildSuggestRequest(session, edit, p, { kind: 'slot_more', slotId: 's0', offset: 30 })).toMatchObject({ match: 'prefix', prefix_mode: 'spelling' });
  });

  it('asks for no line matches in prefix mode (the server has none)', () => {
    const p = { ...params, match: { match: 'prefix', prefixMode: 'sound' } as const };
    expect(buildSuggestRequest(session, edit, p, { kind: 'first' })).toMatchObject({ line_matches: false });
  });
});

describe('buildSuggestRequest sets', () => {
  it('leaves sets to the server default on the first page', () => {
    const req = buildSuggestRequest(session, edit, params, { kind: 'first' });
    expect(req).not.toHaveProperty('sets');
    expect(req).not.toHaveProperty('set_limit');
  });

  it('turns sets off on later pages (sets reload with the columns only)', () => {
    expect(buildSuggestRequest(session, edit, params, { kind: 'slot_more', slotId: 's0', offset: 30 })).toMatchObject({ sets: false });
    expect(buildSuggestRequest(session, edit, params, { kind: 'line_more', offset: 30 })).toMatchObject({ sets: false });
  });
});

describe('results sets and match', () => {
  it('reads absent sets as [] and absent echoes as rhyme / sound', () => {
    const r = firstPageResults(response(), new Set());
    expect(r.sets).toEqual([]);
    expect(r.match).toEqual({ match: 'rhyme', prefixMode: 'sound' });
  });

  it('keeps the sets and the applied match of the first page', () => {
    const sets = [pset([['s0', 'dict:a', 'ready'], ['s1', 'dict:c', 'strong']])];
    const r = firstPageResults(response({ sets, match: 'prefix', prefix_mode: 'spelling' }), new Set());
    expect(r.sets).toEqual(sets);
    expect(r.match).toEqual({ match: 'prefix', prefixMode: 'spelling' });
  });

  it('drops sets holding a dismissed candidate, on load and on dismiss', () => {
    const a = pset([['s0', 'dict:a', 'ready'], ['s1', 'dict:c', 'strong']]);
    const b = pset([['s0', 'dict:b', 'steady'], ['s1', 'dict:c', 'strong']]);
    expect(firstPageResults(response({ sets: [a, b] }), new Set(['dict:b'])).sets).toEqual([a]);
    const r = firstPageResults(response({ sets: [a, b] }), new Set());
    expect(dismissFromResults(r, 'dict:a').sets).toEqual([b]);
    expect(dismissFromResults(r, 'dict:c').sets).toEqual([]);
    expect(dismissFromResults(r, 'dict:zzz').sets).toBe(r.sets);
  });

  it('later pages keep the sets and match of the first page', () => {
    const sets = [pset([['s0', 'dict:a', 'ready'], ['s1', 'dict:c', 'strong']])];
    const r = firstPageResults(response({ sets, match: 'prefix' }), new Set());
    const more = response({ slots: [{ slot: pslot('s0', [[0, 0, 1], [1, 0, 1]]), candidates: [pcand('dict:z', 'zed', 0.7)], total: 40 }] });
    const paged = appendSlotPage(r, 's0', 30, more, new Set());
    expect(paged.sets).toBe(r.sets);
    expect(paged.match).toEqual(r.match);
    expect(appendLineMatches(r, 30, response(), new Set()).sets).toBe(r.sets);
  });
});

describe('set helpers', () => {
  const set = pset([['s0', 'dict:a', 'ready'], ['s1', 'dict:c', 'strong']]);

  it('setsOf reads absent as []', () => {
    expect(setsOf(response())).toEqual([]);
    expect(setsOf(response({ sets: [set] }))).toEqual([set]);
  });

  it('setTexts lists the picks in slot order', () => {
    expect(setTexts(set)).toEqual(['ready', 'strong']);
  });

  it('picksFromSet replaces the tray with the set, one pick per slot', () => {
    const picks = picksFromSet(set, new Set(['s0', 's1']));
    expect([...picks]).toEqual([
      ['s0', { candidateId: 'dict:a', text: 'ready' }],
      ['s1', { candidateId: 'dict:c', text: 'strong' }],
    ]);
  });

  it('picksFromSet skips picks of slots that are gone', () => {
    expect([...picksFromSet(set, new Set(['s1'])).keys()]).toEqual(['s1']);
  });

  it('isTraySet: the tray holds exactly the set', () => {
    const ids = new Set(['s0', 's1']);
    expect(isTraySet(set, picksFromSet(set, ids))).toBe(true);
    expect(isTraySet(set, EMPTY_PICKS)).toBe(false);
    const partial = togglePick(EMPTY_PICKS, 's0', { candidateId: 'dict:a', text: 'ready' });
    expect(isTraySet(set, partial)).toBe(false);
    const extra = togglePick(picksFromSet(set, ids), 's9', { candidateId: 'dict:q', text: 'q' });
    expect(isTraySet(set, extra)).toBe(false);
  });
});
