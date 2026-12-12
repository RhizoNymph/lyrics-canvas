import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { currentMatch, useRhymeMatchStore } from './rhymeMatchStore';
import { MATCH_STORAGE_KEY } from '@/lib/rhyme/match';

let data: Record<string, string>;
const setItem = vi.fn((k: string, v: string) => {
  data[k] = v;
});

beforeEach(() => {
  data = {};
  setItem.mockClear();
  vi.stubGlobal('localStorage', { getItem: (k: string) => (k in data ? data[k] : null), setItem });
  useRhymeMatchStore.setState({ setting: { match: 'rhyme', prefixMode: 'sound' } });
});

afterEach(() => vi.unstubAllGlobals());

const store = () => useRhymeMatchStore.getState();

describe('rhymeMatchStore', () => {
  it('starts on rhyme', () => {
    expect(currentMatch()).toEqual({ match: 'rhyme', prefixMode: 'sound' });
  });

  it('switches to prefix keeping the sub-toggle, and remembers it', () => {
    store().setMatch('prefix');
    expect(currentMatch()).toEqual({ match: 'prefix', prefixMode: 'sound' });
    expect(JSON.parse(data[MATCH_STORAGE_KEY])).toEqual({ match: 'prefix', prefixMode: 'sound' });
  });

  it('remembers the prefix mode across a trip back to rhyme', () => {
    store().setMatch('prefix');
    store().setPrefixMode('spelling');
    store().setMatch('rhyme');
    expect(currentMatch()).toEqual({ match: 'rhyme', prefixMode: 'spelling' });
    store().setMatch('prefix');
    expect(currentMatch()).toEqual({ match: 'prefix', prefixMode: 'spelling' });
  });

  it('does not write when nothing changes', () => {
    store().setMatch('rhyme');
    store().setPrefixMode('sound');
    expect(setItem).not.toHaveBeenCalled();
  });

  it('keeps a new object only on change (selectors stay stable)', () => {
    const before = store().setting;
    store().setMatch('rhyme');
    expect(store().setting).toBe(before);
  });

  it('keeps the setting in memory when storage refuses the write', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    setItem.mockImplementationOnce(() => {
      throw new Error('QuotaExceededError');
    });
    store().setMatch('prefix');
    expect(currentMatch().match).toBe('prefix');
  });
});
