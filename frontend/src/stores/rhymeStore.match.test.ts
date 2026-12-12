import { describe, it, expect, vi, beforeEach } from 'vitest';
import { nlpApi } from '@/api/client';
import { useRhymeStore } from './rhymeStore';
import { useCanvasStore } from './canvasStore';
import { useRhymeOrderStore } from './rhymeOrderStore';
import { useRhymeRhythmFitStore } from './rhymeRhythmFitStore';
import { useRhymeMatchStore } from './rhymeMatchStore';
import { RHYTHM_OFF } from '@/lib/rhyme/rhythmFit';
import { RHYME_PAGE_SIZE } from '@/types/rhyme';
import type { MatchEcho, RhymeCandidate, RhymeSuggestRequest, RhymeSuggestResponse } from '@/types/rhyme';
import type { MatchSetting } from '@/lib/rhyme/match';
import type { Snippet } from '@/types';

vi.mock('@/api/client', () => ({
  nlpApi: { rhymeSuggest: vi.fn() },
  snippetApi: { create: vi.fn() },
  canvasApi: {},
  groupApi: {},
  tagApi: {},
}));

const rhymeSuggest = vi.mocked(nlpApi.rhymeSuggest);

function snippet(id: string, raw_text: string): Snippet {
  return {
    id,
    canvas_id: 'c1',
    placement_id: `p-${id}`,
    canvases: [{ id: 'c1', title: 'Canvas' }],
    snippet_type: 'verse',
    grid_mode: 'auto',
    beats_per_line: null,
    grid_data: { lines: [{ cells: [{ syllable: 'x', stress: 1 }], syllable_count: 1, raw_text }] },
    raw_text,
    position_x: 0,
    position_y: 0,
    width: 200,
    height: 100,
    z_index: 0,
    list_rank: 'a0',
    score: null,
    score_view: false,
    group_id: null,
    tags: [],
    created_at: '',
    updated_at: '',
    content_updated_at: '',
  };
}

function cand(id: string, prefix_letters: number | null = null): RhymeCandidate {
  return {
    id,
    text: id,
    provenance: 'dictionary',
    ephemeral: true,
    syllable_count: 1,
    stress: '1',
    rhyme_key: ['IH', 'N'],
    syllables: [],
    grid_line: { cells: [], syllable_count: 1, raw_text: id },
    tags: [],
    score: 0.9,
    match_depth: 1,
    best_anchor_id: 'note:a:0:0',
    fits_slot: true,
    alignment: [],
    source: 'dictionary',
    prefix_letters,
  };
}

function response(candidates: RhymeCandidate[], total: number, echo: MatchEcho = {}): { data: RhymeSuggestResponse } {
  return { data: { anchors: [], candidates, total, elapsed_ms: 1, ...echo } };
}

const lastRequest = (): RhymeSuggestRequest => rhymeSuggest.mock.calls[rhymeSuggest.mock.calls.length - 1][0];
const setMatch = (setting: MatchSetting) => useRhymeMatchStore.setState({ setting });

beforeEach(() => {
  vi.clearAllMocks();
  useCanvasStore.setState({
    canvasId: 'c1',
    snippets: new Map([['a', snippet('a', 'orange door hinge')]]),
    selectedSnippetIds: new Set(['a']),
    viewport: { x: 0, y: 0, zoom: 1 },
    past: [],
    future: [],
  });
  useRhymeOrderStore.setState({ order: 'rhyme' });
  useRhymeRhythmFitStore.setState({ on: false });
  setMatch({ match: 'rhyme', prefixMode: 'sound' });
  useRhymeStore.getState().exit();
  useRhymeStore.setState({
    active: true,
    error: null,
    k: 2,
    minScore: 0.5,
    sources: { notes: true, dictionary: true },
    slotMode: 'from-selection',
    slot: null,
    includeRare: false,
    tagFilterText: '',
    typedAnchor: '',
  });
});

describe('Rhyme | Prefix in the sidebar query', () => {
  it('sends no match fields in rhyme, even with spelling remembered', async () => {
    setMatch({ match: 'rhyme', prefixMode: 'spelling' });
    rhymeSuggest.mockResolvedValueOnce(response([], 0) as never);
    await useRhymeStore.getState().runQuery();
    expect(lastRequest()).not.toHaveProperty('match');
    expect(lastRequest()).not.toHaveProperty('prefix_mode');
    expect(useRhymeStore.getState().matching).toEqual({ match: 'rhyme', prefixMode: 'sound' });
  });

  it('sends match for sound prefix and records the echo', async () => {
    setMatch({ match: 'prefix', prefixMode: 'sound' });
    rhymeSuggest.mockResolvedValueOnce(response([cand('orchard')], 1, { match: 'prefix' }) as never);
    await useRhymeStore.getState().runQuery();
    expect(lastRequest()).toMatchObject({ match: 'prefix' });
    expect(lastRequest()).not.toHaveProperty('prefix_mode');
    expect(useRhymeStore.getState().matching).toEqual({ match: 'prefix', prefixMode: 'sound' });
  });

  it('sends spelling and keeps the candidates prefix_letters', async () => {
    setMatch({ match: 'prefix', prefixMode: 'spelling' });
    rhymeSuggest.mockResolvedValueOnce(response([cand('orchard', 2)], 1, { match: 'prefix', prefix_mode: 'spelling' }) as never);
    await useRhymeStore.getState().runQuery();
    expect(lastRequest()).toMatchObject({ match: 'prefix', prefix_mode: 'spelling' });
    expect(useRhymeStore.getState().candidates[0].prefix_letters).toBe(2);
    expect(useRhymeStore.getState().matching).toEqual({ match: 'prefix', prefixMode: 'spelling' });
  });

  it('never asks for rhythm fit in prefix mode (the server ignores it there)', async () => {
    useRhymeRhythmFitStore.setState({ on: true });
    setMatch({ match: 'prefix', prefixMode: 'sound' });
    rhymeSuggest.mockResolvedValueOnce(response([], 0, { match: 'prefix' }) as never);
    await useRhymeStore.getState().runQuery();
    expect(lastRequest()).not.toHaveProperty('rhythm_fit');
    expect(useRhymeStore.getState().rhythm).toEqual(RHYTHM_OFF);
  });

  it('a More page keeps the match of the loaded list after the switch moved', async () => {
    setMatch({ match: 'prefix', prefixMode: 'spelling' });
    rhymeSuggest.mockResolvedValueOnce(response([cand('a1')], 80, { match: 'prefix', prefix_mode: 'spelling' }) as never);
    await useRhymeStore.getState().runQuery();
    setMatch({ match: 'rhyme', prefixMode: 'spelling' });
    rhymeSuggest.mockResolvedValueOnce(response([cand('a2')], 80, { match: 'prefix', prefix_mode: 'spelling' }) as never);
    await useRhymeStore.getState().loadMore();
    expect(lastRequest()).toMatchObject({ match: 'prefix', prefix_mode: 'spelling', offset: RHYME_PAGE_SIZE });
  });

  it('exit resets the recorded match', async () => {
    setMatch({ match: 'prefix', prefixMode: 'sound' });
    rhymeSuggest.mockResolvedValueOnce(response([], 0, { match: 'prefix' }) as never);
    await useRhymeStore.getState().runQuery();
    useRhymeStore.getState().exit();
    expect(useRhymeStore.getState().matching).toEqual({ match: 'rhyme', prefixMode: 'sound' });
  });
});
