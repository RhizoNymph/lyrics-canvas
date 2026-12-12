import { describe, it, expect } from 'vitest';
import { applySlotEdits, initialEditState } from '@/lib/rhyme/pattern/slotEdit';
import { pline, pslot } from '@/lib/rhyme/pattern/fixtures';
import type { PatternSession, SlotEditState } from '@/lib/rhyme/pattern/types';
import { slotMembersOf, useAsSlotCheck, useAsSlotEdits } from './slot';
import { mgroup, mmember } from './fixtures';

const lines = [pline(0, 'I keep it steady on the beat'), pline(1, 'my feet are ready for the heat'), pline(2, 'never petty always neat')];
const fresh = (): SlotEditState => initialEditState(lines, []);
const session: PatternSession = { canvasId: 'c1', snippetId: 'sn', lineStart: 0, lineEnd: 3 };
const target = { canvasId: 'c1', snippetId: 'sn', lineStart: 0, lineEnd: 3 };

describe('slotMembersOf', () => {
  it('takes the last member on each line, in line order', () => {
    const g = mgroup(0, [mmember(0, 3, 4, [3]), mmember(0, 6, 7, [6]), mmember(1, 3, 4, [3]), mmember(1, 6, 7, [6]), mmember(2, 5, 6, [5])]);
    expect(slotMembersOf(g)).toEqual([
      { line: 0, start: 6, end: 7 },
      { line: 1, start: 6, end: 7 },
      { line: 2, start: 5, end: 6 },
    ]);
  });
});

describe('useAsSlotEdits through the slot reducer', () => {
  it('builds a new slot holding exactly those members', () => {
    const state = fresh();
    const members = [{ line: 0, start: 6, end: 7 }, { line: 1, start: 6, end: 7 }];
    const result = applySlotEdits(state, useAsSlotEdits(state, members));
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.state.slots).toEqual([{ id: 'u0', on: true, members }]);
    expect(result.state.nextUserId).toBe(1);
  });

  it('extends multi-word members to their whole span', () => {
    const state = fresh();
    const members = [{ line: 0, start: 2, end: 4 }, { line: 2, start: 0, end: 2 }];
    const result = applySlotEdits(state, useAsSlotEdits(state, members));
    expect(result.ok && result.state.slots[0].members).toEqual(members);
  });

  it('is placed in slot order next to existing slots', () => {
    const state = initialEditState(lines, [pslot('s0', [[0, 3, 4], [1, 3, 4]])]);
    const result = applySlotEdits(state, useAsSlotEdits(state, [{ line: 0, start: 6, end: 7 }, { line: 1, start: 6, end: 7 }]));
    expect(result.ok && result.state.slots.map((s) => s.id)).toEqual(['s0', 'u0']);
  });

  it('is refused with the reducer error (and no change) when a member is taken by another slot', () => {
    const state = initialEditState(lines, [pslot('s0', [[0, 3, 4], [1, 6, 7]])]);
    const result = applySlotEdits(state, useAsSlotEdits(state, [{ line: 0, start: 6, end: 7 }, { line: 1, start: 6, end: 7 }]));
    expect(result).toEqual({ ok: false, error: { kind: 'overlap', line: 1, ownerId: 's0' } });
  });

  it('is refused when it would break the slot order on a line', () => {
    // s0 is after the new member on line 0 but before it on line 1.
    const state = initialEditState(lines, [pslot('s0', [[0, 6, 7], [1, 0, 1]])]);
    const result = applySlotEdits(state, useAsSlotEdits(state, [{ line: 0, start: 3, end: 4 }, { line: 1, start: 3, end: 4 }]));
    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.kind).toBe('order');
  });

  it('builds nothing for no members', () => {
    expect(useAsSlotEdits(fresh(), [])).toEqual([]);
  });
});

describe('useAsSlotCheck (enablement)', () => {
  const two = mgroup(0, [mmember(0, 6, 7, [6]), mmember(1, 6, 7, [6])]);
  const one = mgroup(1, [mmember(0, 1, 2, [1]), mmember(0, 6, 7, [6])]);

  it('is disabled for groups on one line', () => {
    expect(useAsSlotCheck(one, { kind: 'ready', session }, target)).toEqual({ ok: false, reason: 'one_line' });
  });

  it('needs Pattern mode ready on the same snippet, covering the group lines', () => {
    expect(useAsSlotCheck(two, { kind: 'off' }, target)).toEqual({ ok: false, reason: 'pattern_off' });
    expect(useAsSlotCheck(two, { kind: 'detecting', session }, target)).toEqual({ ok: false, reason: 'pattern_loading' });
    expect(useAsSlotCheck(two, { kind: 'detect_failed', session }, target)).toEqual({ ok: false, reason: 'pattern_off' });
    expect(useAsSlotCheck(two, { kind: 'ready', session: { ...session, snippetId: 'other' } }, target)).toEqual({ ok: false, reason: 'other_range' });
    expect(useAsSlotCheck(two, { kind: 'ready', session: { ...session, lineStart: 1 } }, target)).toEqual({ ok: false, reason: 'other_range' });
    expect(useAsSlotCheck(two, { kind: 'ready', session }, target)).toEqual({ ok: true, members: [{ line: 0, start: 6, end: 7 }, { line: 1, start: 6, end: 7 }] });
  });
});
