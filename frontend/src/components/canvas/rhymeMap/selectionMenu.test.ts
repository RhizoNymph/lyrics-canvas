import { describe, it, expect, vi } from 'vitest';
import { RHYME_MAP_ACTION_LABEL, selectionMenuItems } from './selectionMenu';

const ok = { ok: true as const, rows: { rowStart: 0, rowEnd: 2 }, range: { lineStart: 0, lineEnd: 2 }, patternRange: true };

describe('selectionMenuItems', () => {
  it('puts "Rhymes in these lines" beside "Add to word bank" for a text selection', () => {
    const addToBank = vi.fn();
    const openMap = vi.fn();
    const items = selectionMenuItems({ text: 'steady', map: ok, addToBank, openMap });
    expect(items.map((i) => [i.label, i.shortcut, i.disabled ?? null])).toEqual([
      ['Add to word bank', 'Ctrl+Shift+B', null],
      [RHYME_MAP_ACTION_LABEL, 'Ctrl+Shift+M or Alt+Shift+M', null],
    ]);
    items[0].onSelect();
    items[1].onSelect();
    expect(addToBank).toHaveBeenCalledWith('steady');
    expect(openMap).toHaveBeenCalledWith(ok);
  });

  it('offers only the map for cell and row selections', () => {
    const items = selectionMenuItems({ text: null, map: ok, addToBank: vi.fn(), openMap: vi.fn() });
    expect(items.map((i) => i.key)).toEqual(['rhyme-map']);
  });

  it('disables the map with the reason when the lines cannot be mapped', () => {
    const openMap = vi.fn();
    const items = selectionMenuItems({ text: '  ', map: { ok: false, reason: 'no_words' }, addToBank: vi.fn(), openMap });
    expect(items.map((i) => [i.key, i.disabled])).toEqual([['rhyme-map', 'Those lines have no words.']]);
    items[0].onSelect();
    expect(openMap).not.toHaveBeenCalled();
  });

  it('is empty without a selection', () => {
    expect(selectionMenuItems({ text: null, map: null, addToBank: vi.fn(), openMap: vi.fn() })).toEqual([]);
  });
});
