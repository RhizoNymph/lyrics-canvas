import { describe, it, expect, vi, beforeEach } from 'vitest';
import { rhymeMapApi, rhymePatternApi } from '@/api/client';
import { useRhymeMapStore } from './rhymeMapStore';
import type { OpenMapView } from './rhymeMapStore';
import { useRhymePatternStore } from './rhymePatternStore';
import { useCanvasStore } from './canvasStore';
import { useRhymeStore } from './rhymeStore';
import { useUIStore } from './uiStore';
import { registerEditorBridge } from '@/components/canvas/editorBridge';
import { RhymeMapError } from '@/lib/rhyme/map/errors';
import { mgroup, mmember, mresponse } from '@/lib/rhyme/map/fixtures';
import { pline, pslot } from '@/lib/rhyme/pattern/fixtures';
import type { RhymeMapResponse } from '@/types/rhymeMap';
import type { PatternDetectResponse } from '@/types/rhymePattern';

vi.mock('@/api/client', () => ({
  rhymeMapApi: { map: vi.fn() },
  rhymePatternApi: { detect: vi.fn(), suggest: vi.fn() },
  nlpApi: { rhymeSuggest: vi.fn() },
  snippetApi: { create: vi.fn() },
  wordBankApi: {},
  canvasApi: {},
  groupApi: {},
  tagApi: {},
}));

const map = vi.mocked(rhymeMapApi.map);
const detect = vi.mocked(rhymePatternApi.detect);
const suggest = vi.mocked(rhymePatternApi.suggest);

const store = () => useRhymeMapStore.getState();
const open = (): OpenMapView => {
  const v = store().view;
  if (v.kind !== 'open') throw new Error('expected open');
  return v;
};

const texts = ['I keep it steady on the beat', 'my feet are ready for the heat', 'never petty always neat'];
const twoLineGroup = mgroup(0, [mmember(0, 3, 4, [3], 'steady'), mmember(0, 6, 7, [6], 'beat'), mmember(1, 6, 7, [6], 'heat'), mmember(2, 3, 4, [3], 'neat')], { band: 'perfect' });
const oneLineGroup = mgroup(1, [mmember(1, 1, 2, [1], 'feet'), mmember(1, 3, 4, [3], 'ready')]);
const body: RhymeMapResponse = mresponse(0, texts, [twoLineGroup, oneLineGroup]);

const detected: PatternDetectResponse = { lines: texts.map((t, i) => pline(i, t)), slots: [], elapsed_ms: 1 };

const check = (lineStart: number, lineEnd: number, patternRange = lineEnd - lineStart >= 2) => ({
  ok: true as const,
  rows: { rowStart: lineStart, rowEnd: lineEnd },
  range: { lineStart, lineEnd },
  patternRange,
});

let flush: ReturnType<typeof vi.fn>;
let unregister: () => void;

beforeEach(() => {
  vi.clearAllMocks();
  vi.useRealTimers();
  useCanvasStore.setState({ canvasId: 'c1', snippets: new Map(), selectedSnippetIds: new Set(), viewport: { x: 0, y: 0, zoom: 1 }, past: [], future: [] });
  useRhymeStore.setState({ minScore: 0.5, sources: { notes: true, dictionary: true }, includeRare: false, tagFilterText: '' });
  useUIStore.setState({ rightPanel: 'none' });
  useRhymePatternStore.getState().exit();
  store().close();
  useRhymeMapStore.setState({ options: { match: 'rhyme', prefixMode: 'sound', strength: 'near' } });
  unregister?.();
  flush = vi.fn().mockResolvedValue(undefined);
  unregister = registerEditorBridge('sn', { flush, reload: vi.fn() });
  detect.mockResolvedValue(detected);
  suggest.mockResolvedValue({ slots: [], line_matches: [], line_match_total: 0, elapsed_ms: 1 });
});

describe('open', () => {
  it('saves the editor first, then maps the lines', async () => {
    map.mockResolvedValueOnce(body);
    store().open('sn', check(0, 1));
    expect(open().result.kind).toBe('loading');
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    expect(flush).toHaveBeenCalledTimes(1);
    expect(flush.mock.invocationCallOrder[0]).toBeLessThan(map.mock.invocationCallOrder[0]);
    expect(map).toHaveBeenCalledWith({ canvas_id: 'c1', snippet_id: 'sn', line_start: 0, line_end: 1, min_score: 0.75 });
    expect(open().target).toEqual({ canvasId: 'c1', snippetId: 'sn', lineStart: 0, lineEnd: 1 });
  });

  it('a single line does not open the sidebar or Pattern mode', async () => {
    map.mockResolvedValueOnce(body);
    store().open('sn', check(1, 2));
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    expect(useUIStore.getState().rightPanel).toBe('none');
    expect(detect).not.toHaveBeenCalled();
  });

  it('2+ lines open the rhyme sidebar in Pattern mode on the same range, after the save', async () => {
    map.mockResolvedValueOnce(body);
    useUIStore.setState({ rightPanel: 'words' });
    store().open('sn', check(0, 3));
    expect(useUIStore.getState().rightPanel).toBe('rhymes');
    await vi.waitFor(() => expect(useRhymePatternStore.getState().view.kind).toBe('ready'));
    expect(detect).toHaveBeenCalledWith(expect.objectContaining({ snippet_id: 'sn', line_start: 0, line_end: 3 }));
    expect(flush.mock.invocationCallOrder[0]).toBeLessThan(detect.mock.invocationCallOrder[0]);
  });

  it('does nothing without an open canvas', () => {
    useCanvasStore.setState({ canvasId: null });
    store().open('sn', check(0, 1));
    expect(store().view.kind).toBe('off');
    expect(map).not.toHaveBeenCalled();
  });

  it('shows a typed failure', async () => {
    map.mockRejectedValueOnce(new RhymeMapError('range_invalid', 'no words', 422));
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(open().result.kind).toBe('failed'));
    const r = open().result;
    expect(r.kind === 'failed' && r.error.kind).toBe('range_invalid');
  });

  it('a failed save is a save_failed error and nothing is asked', async () => {
    flush.mockRejectedValueOnce(new Error('score does not fit'));
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(open().result.kind).toBe('failed'));
    const r = open().result;
    expect(r.kind === 'failed' && r.error).toMatchObject({ kind: 'save_failed', message: 'score does not fit' });
    expect(map).not.toHaveBeenCalled();
  });

  it('maps without saving when no editor is open for the snippet', async () => {
    unregister();
    map.mockResolvedValueOnce(body);
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    expect(flush).not.toHaveBeenCalled();
  });
});

describe('controls and re-runs', () => {
  it('switching match, prefix mode or strength re-maps the same lines', async () => {
    map.mockResolvedValue(body);
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    store().setMatch('prefix');
    await vi.waitFor(() => expect(map).toHaveBeenCalledTimes(2));
    expect(map.mock.calls[1][0]).toMatchObject({ match: 'prefix' });
    store().setPrefixMode('spelling');
    await vi.waitFor(() => expect(map).toHaveBeenCalledTimes(3));
    expect(map.mock.calls[2][0]).toMatchObject({ match: 'prefix', prefix_mode: 'spelling' });
    store().setStrength('perfect');
    await vi.waitFor(() => expect(map).toHaveBeenCalledTimes(4));
    expect(map.mock.calls[3][0]).toMatchObject({ min_score: 0.95 });
    expect(store().options).toEqual({ match: 'prefix', prefixMode: 'spelling', strength: 'perfect' });
  });

  it('options change without a request while closed', () => {
    store().setStrength('strong');
    expect(store().options.strength).toBe('strong');
    expect(map).not.toHaveBeenCalled();
  });

  it('keeps the previous map while re-running, and drops stale answers', async () => {
    let resolveFirst: (r: RhymeMapResponse) => void = () => undefined;
    map.mockImplementationOnce(() => new Promise((r) => { resolveFirst = r; }));
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(map).toHaveBeenCalledTimes(1));
    const second = mresponse(0, texts, [twoLineGroup]);
    map.mockResolvedValueOnce(second);
    store().rerun(check(0, 2, false));
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    resolveFirst(body);
    await Promise.resolve();
    await Promise.resolve();
    const r = open().result;
    expect(r.kind === 'ready' && r.response).toBe(second);
    expect(open().target.lineEnd).toBe(2);
    map.mockImplementationOnce(() => new Promise(() => undefined));
    store().rerun(null);
    await vi.waitFor(() => expect(open().result.kind).toBe('loading'));
    const loading = open().result;
    expect(loading.kind === 'loading' && loading.previous).toBe(second);
  });

  it('a rerun with a range that is no longer valid fails locally', async () => {
    map.mockResolvedValueOnce(body);
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    store().rerun({ ok: false, reason: 'no_words' });
    const r = open().result;
    expect(r.kind === 'failed' && r.error.kind).toBe('range_invalid');
    expect(map).toHaveBeenCalledTimes(1);
  });

  it('rerun does nothing while closed', () => {
    store().rerun(null);
    expect(map).not.toHaveBeenCalled();
  });
});

describe('groups', () => {
  it('focusing a chip toggles it, and a re-run keeps a focus that still exists', async () => {
    map.mockResolvedValue(body);
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    store().focusGroup('g1');
    expect(open().focusedGroupId).toBe('g1');
    store().focusGroup('g1');
    expect(open().focusedGroupId).toBeNull();
    store().focusGroup('g0');
    map.mockResolvedValueOnce(mresponse(0, texts, [oneLineGroup]));
    store().rerun(null);
    await vi.waitFor(() => expect(open().result.kind === 'ready' && open().result).toBeTruthy());
    await vi.waitFor(() => expect(open().focusedGroupId).toBeNull());
  });

  it('close drops everything and ignores a late answer', async () => {
    let resolve: (r: RhymeMapResponse) => void = () => undefined;
    map.mockImplementationOnce(() => new Promise((r) => { resolve = r; }));
    store().open('sn', check(0, 1));
    await vi.waitFor(() => expect(map).toHaveBeenCalled());
    store().close();
    resolve(body);
    await Promise.resolve();
    expect(store().view.kind).toBe('off');
  });
});

describe('useAsSlot', () => {
  async function openPattern() {
    map.mockResolvedValueOnce(body);
    store().open('sn', check(0, 3));
    await vi.waitFor(() => expect(open().result.kind).toBe('ready'));
    await vi.waitFor(() => expect(useRhymePatternStore.getState().view.kind).toBe('ready'));
  }

  it('adds the last member on each line as a new slot through the pattern reducer', async () => {
    await openPattern();
    expect(store().useAsSlot('g0')).toBeNull();
    const pv = useRhymePatternStore.getState().view;
    expect(pv.kind === 'ready' && pv.edit.slots).toEqual([
      { id: 'u0', on: true, members: [{ line: 0, start: 6, end: 7 }, { line: 1, start: 6, end: 7 }, { line: 2, start: 3, end: 4 }] },
    ]);
    expect(store().notice).toBe('Added slot from "beat", "heat", "neat".');
  });

  it('shows the reducer refusal and changes nothing', async () => {
    detect.mockResolvedValueOnce({ ...detected, slots: [pslot('s0', [[0, 3, 4], [1, 6, 7]])] });
    await openPattern();
    const before = useRhymePatternStore.getState().view;
    const message = store().useAsSlot('g0');
    expect(message).toBe('Those words already belong to slot A.');
    expect(store().notice).toBe('Those words already belong to slot A.');
    expect(useRhymePatternStore.getState().view).toBe(before);
  });

  it('is refused for a one-line group and when Pattern mode is off', async () => {
    await openPattern();
    expect(store().useAsSlot('g1')).toBe('A slot needs members on 2+ lines.');
    useRhymePatternStore.getState().exit();
    expect(store().useAsSlot('g0')).toBe('Pattern mode is not open on these lines (map them again to reopen it).');
    expect(store().useAsSlot('nope')).toBe('That group is gone.');
  });
});
