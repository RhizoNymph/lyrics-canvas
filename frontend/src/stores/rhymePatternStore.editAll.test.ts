import { describe, it, expect, vi, beforeEach } from 'vitest';
import { rhymePatternApi } from '@/api/client';
import { useRhymePatternStore } from './rhymePatternStore';
import { useCanvasStore } from './canvasStore';
import { useRhymeStore } from './rhymeStore';
import { pline, pslot } from '@/lib/rhyme/pattern/fixtures';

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

beforeEach(async () => {
  vi.clearAllMocks();
  useCanvasStore.setState({ canvasId: 'c1' });
  useRhymeStore.setState({ minScore: 0.5, sources: { notes: true, dictionary: true }, includeRare: false, tagFilterText: '' });
  store().exit();
  detect.mockResolvedValue({ lines: [pline(0, 'a b c'), pline(1, 'd e f g')], slots: [pslot('s0', [[0, 0, 1], [1, 2, 3]])], elapsed_ms: 1 });
  suggest.mockResolvedValue({ slots: [], line_matches: [], line_match_total: 0, elapsed_ms: 1 });
  store().enter('sn', { lineStart: 0, lineEnd: 2 });
  await vi.waitFor(() => expect(store().view.kind).toBe('ready'));
});

describe('editAll', () => {
  it('applies every edit and clears the notice', () => {
    useRhymePatternStore.setState({ notice: 'old' });
    const refused = store().editAll([
      { type: 'new_slot', line: 0, word: 2 },
      { type: 'add', slotId: 'u0', line: 1, word: 3 },
    ]);
    expect(refused).toBeNull();
    const v = store().view;
    expect(v.kind === 'ready' && v.edit.slots.map((s) => s.id)).toEqual(['s0', 'u0']);
    expect(store().notice).toBeNull();
  });

  it('is all or nothing: a refusal keeps the slots and names the new slot "(new)"', () => {
    const before = store().view;
    // u0 at word 2 on line 0 is after s0; at word 0 on line 1 it would be before s0 (out of order).
    const refused = store().editAll([
      { type: 'new_slot', line: 0, word: 2 },
      { type: 'add', slotId: 'u0', line: 1, word: 0 },
    ]);
    expect(refused).toBe('That would put slot (new) out of order on line 2.');
    expect(store().notice).toBe(refused);
    expect(store().view).toBe(before);
  });

  it('refuses while Pattern mode is off', () => {
    store().exit();
    expect(store().editAll([{ type: 'new_slot', line: 0, word: 0 }])).toBe('Pattern mode is not open.');
  });
});
