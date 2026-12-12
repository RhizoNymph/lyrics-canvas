import { describe, it, expect, vi, beforeEach } from 'vitest';
import { rhymePatternApi } from '@/api/client';
import { useRhymePatternStore } from './rhymePatternStore';
import type { ReadyView } from './rhymePatternStore';
import { useCanvasStore } from './canvasStore';
import { useRhymeStore } from './rhymeStore';
import { useRhymeOrderStore } from './rhymeOrderStore';
import { useRhymeMatchStore } from './rhymeMatchStore';
import { useWordBankStore } from './wordBankStore';
import { pcand, pline, pslot } from '@/lib/rhyme/pattern/fixtures';
import type { PatternDetectResponse, PatternSet, PatternSuggestRequest, PatternSuggestResponse } from '@/types/rhymePattern';
import type { Snippet } from '@/types';

vi.mock('@/api/client', () => ({
  rhymePatternApi: { detect: vi.fn(), suggest: vi.fn() },
  nlpApi: { rhymeSuggest: vi.fn() },
  snippetApi: { create: vi.fn() },
  wordBankApi: {},
  canvasApi: {},
  groupApi: {},
  tagApi: {},
}));

const detect = vi.mocked(rhymePatternApi.detect);
const suggest = vi.mocked(rhymePatternApi.suggest);
const store = () => useRhymePatternStore.getState();
const view = (): ReadyView => {
  const v = store().view;
  if (v.kind !== 'ready') throw new Error(`expected ready, got ${v.kind}`);
  return v;
};

const detected: PatternDetectResponse = {
  lines: [pline(0, 'steady when the pressure on'), pline(1, 'already heavy weather wrong')],
  slots: [pslot('s0', [[0, 0, 1], [1, 1, 2]]), pslot('s1', [[0, 4, 5], [1, 3, 4]])],
  elapsed_ms: 1,
};

function pset(picks: Array<[string, string, string]>, score = 0.9): PatternSet {
  return {
    picks: picks.map(([slotId, id, text]) => ({ slot_id: slotId, candidate: pcand(id, text, score) })),
    score,
    weakest: score,
    mean: score,
    fits: picks.length,
    band: 'strong',
    similarity: null,
  };
}

const setA = pset([['s0', 'dict:a', 'steady'], ['s1', 'dict:c', 'strong']]);
const setB = pset([['s0', 'dict:b', 'heady'], ['s1', 'dict:d', 'long']], 0.8);

function body(over: Partial<PatternSuggestResponse> = {}): PatternSuggestResponse {
  return {
    slots: detected.slots.map((slot) => ({ slot, candidates: [pcand(`dict:${slot.id}`, `w ${slot.id}`, 0.9)], total: 45 })),
    line_matches: [],
    line_match_total: 0,
    elapsed_ms: 1,
    ...over,
  };
}

const lastSuggest = (): PatternSuggestRequest => suggest.mock.calls[suggest.mock.calls.length - 1][0];

async function enterReady(first: PatternSuggestResponse) {
  detect.mockResolvedValueOnce(detected);
  suggest.mockResolvedValueOnce(first);
  store().enter('sn', { lineStart: 0, lineEnd: 2 });
  await vi.waitFor(() => expect(store().suggest.kind).toBe('done'));
}

beforeEach(() => {
  vi.clearAllMocks();
  useCanvasStore.setState({
    canvasId: 'c1',
    snippets: new Map([['sn', { id: 'sn', raw_text: 'x', position_x: 0, position_y: 0, width: 200, height: 100 } as unknown as Snippet]]),
    selectedSnippetIds: new Set(['sn']),
    viewport: { x: 0, y: 0, zoom: 1 },
  });
  useRhymeStore.setState({ minScore: 0.5, sources: { notes: true, dictionary: true }, includeRare: false, tagFilterText: '' });
  useRhymeOrderStore.setState({ order: 'rhyme' });
  useRhymeMatchStore.setState({ setting: { match: 'rhyme', prefixMode: 'sound' } });
  store().exit();
});

describe('pattern suggest match', () => {
  it('sends no match fields in rhyme', async () => {
    await enterReady(body());
    expect(lastSuggest()).not.toHaveProperty('match');
    expect(lastSuggest()).not.toHaveProperty('prefix_mode');
    expect(view().results?.match).toEqual({ match: 'rhyme', prefixMode: 'sound' });
  });

  it('sends the prefix switch and records the applied echo', async () => {
    useRhymeMatchStore.setState({ setting: { match: 'prefix', prefixMode: 'spelling' } });
    await enterReady(body({ match: 'prefix', prefix_mode: 'spelling' }));
    expect(lastSuggest()).toMatchObject({ match: 'prefix', prefix_mode: 'spelling', line_matches: false });
    expect(view().results?.match).toEqual({ match: 'prefix', prefixMode: 'spelling' });
  });

  it('a slot page keeps the match of its columns after the switch moved', async () => {
    useRhymeMatchStore.setState({ setting: { match: 'prefix', prefixMode: 'sound' } });
    await enterReady(body({ match: 'prefix' }));
    useRhymeMatchStore.setState({ setting: { match: 'rhyme', prefixMode: 'sound' } });
    suggest.mockResolvedValueOnce(body({ match: 'prefix' }));
    await store().loadMoreSlot('s0');
    expect(lastSuggest()).toMatchObject({ match: 'prefix', offsets: { s0: 30 }, sets: false });
  });

  it('a new first page uses the new switch', async () => {
    useRhymeMatchStore.setState({ setting: { match: 'prefix', prefixMode: 'sound' } });
    await enterReady(body({ match: 'prefix' }));
    useRhymeMatchStore.setState({ setting: { match: 'rhyme', prefixMode: 'sound' } });
    suggest.mockResolvedValueOnce(body());
    await store().runSuggest();
    expect(lastSuggest()).not.toHaveProperty('match');
    expect(view().results?.match.match).toBe('rhyme');
  });
});

describe('sets', () => {
  it('loads the sets with the first page and reloads them with the columns', async () => {
    await enterReady(body({ sets: [setA, setB] }));
    expect(lastSuggest()).not.toHaveProperty('sets');
    expect(view().results?.sets).toEqual([setA, setB]);
    suggest.mockResolvedValueOnce(body({ sets: [setB] }));
    await store().runSuggest();
    expect(view().results?.sets).toEqual([setB]);
  });

  it('an absent sets field reads as no sets', async () => {
    await enterReady(body());
    expect(view().results?.sets).toEqual([]);
  });

  it('a slot page keeps the loaded sets', async () => {
    await enterReady(body({ sets: [setA] }));
    suggest.mockResolvedValueOnce(body());
    await store().loadMoreSlot('s0');
    expect(view().results?.sets).toEqual([setA]);
  });

  it('applySet replaces the tray with the whole set', async () => {
    await enterReady(body({ sets: [setA, setB] }));
    store().togglePick('s0', pcand('dict:x', 'ready', 0.9));
    store().applySet(setB);
    expect([...view().picks]).toEqual([
      ['s0', { candidateId: 'dict:b', text: 'heady' }],
      ['s1', { candidateId: 'dict:d', text: 'long' }],
    ]);
  });

  it('applySet drops picks of slots outside the set', async () => {
    await enterReady(body({ sets: [setA] }));
    const half = pset([['s0', 'dict:a', 'steady']]);
    store().togglePick('s1', pcand('dict:q', 'wrong', 0.9));
    store().applySet(half);
    expect([...view().picks.keys()]).toEqual(['s0']);
  });

  it('applySet is a no-op outside a ready session', () => {
    store().applySet(setA);
    expect(store().view.kind).toBe('off');
  });

  it('dismissing a candidate drops the sets holding it and its pick', async () => {
    await enterReady(body({ sets: [setA, setB] }));
    store().applySet(setA);
    store().dismiss('dict:a');
    expect(view().results?.sets).toEqual([setB]);
    expect([...view().picks.keys()]).toEqual(['s1']);
  });

  it('addSetToBank adds the set words as one batch', async () => {
    await enterReady(body({ sets: [setA] }));
    const addFromText = vi.fn().mockResolvedValue({ ok: true, value: { created: [], existing: [] } });
    useWordBankStore.setState({ addFromText });
    await store().addSetToBank(setA);
    expect(addFromText).toHaveBeenCalledWith('steady, strong', 'rhyme');
  });
});
