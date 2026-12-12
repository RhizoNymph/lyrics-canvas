import { describe, it, expect, vi, beforeEach } from 'vitest';
import { wordBankApi } from '@/api/client';
import { useWordBankQueryStore } from './wordBankQueryStore';
import { useWordBankStore } from './wordBankStore';
import { useRhymeOrderStore } from './rhymeOrderStore';
import { useRhymeMatchStore } from './rhymeMatchStore';
import { EMPTY_FILTER } from '@/lib/tagFilter';
import { EMPTY_SELECTION, rhymesBody } from '@/lib/wordBank';
import { bw } from '@/lib/wordBank/fixtures';

vi.mock('@/api/client', () => ({
  wordBankApi: { list: vi.fn(), add: vi.fn(), rename: vi.fn(), delete: vi.fn(), setTag: vi.fn(), rhymes: vi.fn(), families: vi.fn(), related: vi.fn() },
  tagApi: {},
  tagPresetApi: {},
  nlpApi: {},
  snippetApi: {},
  canvasApi: {},
  groupApi: {},
}));

const api = vi.mocked(wordBankApi);
const q = () => useWordBankQueryStore.getState();
const anchor = { text: 'confidence', rhyme_key: ['AH0', 'N', 'S'], syllable_count: 3 };

beforeEach(() => {
  vi.clearAllMocks();
  q().reset();
  useRhymeOrderStore.setState({ order: 'rhyme' });
  useRhymeMatchStore.setState({ setting: { match: 'rhyme', prefixMode: 'sound' } });
  useWordBankStore.setState({ words: [bw('a', 'confidence', 1)], filter: EMPTY_FILTER, filterRestored: true, selection: EMPTY_SELECTION, addTagIds: [], notice: null, revision: 0 });
});

describe('rhymesBody match fields', () => {
  it('sends nothing for rhyme or an absent setting', () => {
    expect(rhymesBody({ kind: 'word', wordId: 'a' }, EMPTY_FILTER, 0.5, 'rhyme', { match: 'rhyme', prefixMode: 'spelling' })).toEqual({ word_id: 'a', min_score: 0.5 });
    expect(rhymesBody({ kind: 'word', wordId: 'a' }, EMPTY_FILTER, 0.5)).toEqual({ word_id: 'a', min_score: 0.5 });
  });

  it('sends match for sound and prefix_mode for spelling', () => {
    expect(rhymesBody({ kind: 'text', text: 'con' }, EMPTY_FILTER, 0.5, 'rhyme', { match: 'prefix', prefixMode: 'sound' })).toEqual({
      text: 'con', min_score: 0.5, match: 'prefix',
    });
    expect(rhymesBody({ kind: 'text', text: 'con' }, EMPTY_FILTER, 0.5, 'meaning', { match: 'prefix', prefixMode: 'spelling' })).toEqual({
      text: 'con', min_score: 0.5, order: 'meaning', match: 'prefix', prefix_mode: 'spelling',
    });
  });
});

describe('rhymes with: match', () => {
  it('starts on rhyme and sends no match fields', async () => {
    expect(q().rhymesMatch).toEqual({ match: 'rhyme', prefixMode: 'sound' });
    api.rhymes.mockResolvedValueOnce({ anchor, matches: [] });
    await q().loadRhymes({ kind: 'word', wordId: 'a' });
    expect(api.rhymes).toHaveBeenLastCalledWith({ word_id: 'a', min_score: 0.5 });
  });

  it('sends the viewer switch and remembers which match was asked', async () => {
    useRhymeMatchStore.setState({ setting: { match: 'prefix', prefixMode: 'spelling' } });
    const matches = [{ word: bw('b', 'confidant'), score: 0.8, match_depth: 0, prefix_letters: 7 }];
    api.rhymes.mockResolvedValueOnce({ anchor, matches, match: 'prefix', prefix_mode: 'spelling' });
    await q().loadRhymes({ kind: 'word', wordId: 'a' });
    expect(api.rhymes).toHaveBeenLastCalledWith({ word_id: 'a', min_score: 0.5, match: 'prefix', prefix_mode: 'spelling' });
    expect(q().rhymesMatch).toEqual({ match: 'prefix', prefixMode: 'spelling' });
    const r = q().rhymes;
    expect(r.kind === 'ready' && r.value.matches[0].prefix_letters).toBe(7);
  });

  it('reset goes back to rhyme', async () => {
    useRhymeMatchStore.setState({ setting: { match: 'prefix', prefixMode: 'sound' } });
    api.rhymes.mockResolvedValueOnce({ anchor, matches: [] });
    await q().loadRhymes({ kind: 'word', wordId: 'a' });
    q().reset();
    expect(q().rhymesMatch).toEqual({ match: 'rhyme', prefixMode: 'sound' });
  });
});
