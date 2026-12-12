/**
 * "Use as slot": a map group covering 2+ lines becomes a pattern slot made of the group's last member on
 * each line. The slot is built with ordinary slot edits (new_slot, add, extend) so the pattern reducer's
 * rules (overlap, order, at most 8 slots) decide; a refusal comes back as its `SlotEditError`.
 */
import type { Member, PatternSession, SlotEdit, SlotEditState } from '@/lib/rhyme/pattern/types';
import type { MapGroup } from '@/types/rhymeMap';
import { membersByLine } from './cells';
import type { MapTarget } from './options';

/** The last member on each line, in line order. */
export function slotMembersOf(group: MapGroup): Member[] {
  return membersByLine(group).map(([line, members]) => {
    const last = members[members.length - 1];
    return { line, start: last.word_start, end: last.word_end };
  });
}

function grow(slotId: string, member: Member): SlotEdit[] {
  return member.end - 1 > member.start ? [{ type: 'extend', slotId, line: member.line, word: member.end - 1 }] : [];
}

/** Edits that start a new slot (id `u<nextUserId>`) from the first member and add the others. */
export function useAsSlotEdits(state: SlotEditState, members: readonly Member[]): SlotEdit[] {
  if (members.length === 0) return [];
  const slotId = `u${state.nextUserId}`;
  const [first, ...rest] = members;
  const edits: SlotEdit[] = [{ type: 'new_slot', line: first.line, word: first.start }, ...grow(slotId, first)];
  for (const member of rest) edits.push({ type: 'add', slotId, line: member.line, word: member.start }, ...grow(slotId, member));
  return edits;
}

/** The pattern view as far as this check needs it (structurally `PatternView`). */
export interface PatternViewLike {
  readonly kind: 'off' | 'detecting' | 'detect_failed' | 'ready';
  readonly session?: PatternSession;
}

export type UseAsSlotProblem = 'one_line' | 'pattern_off' | 'pattern_loading' | 'other_range';

export type UseAsSlotCheck = { readonly ok: true; readonly members: Member[] } | { readonly ok: false; readonly reason: UseAsSlotProblem };

export function useAsSlotCheck(group: MapGroup, pattern: PatternViewLike, target: MapTarget): UseAsSlotCheck {
  const members = slotMembersOf(group);
  if (members.length < 2) return { ok: false, reason: 'one_line' };
  if (pattern.kind === 'detecting') return { ok: false, reason: 'pattern_loading' };
  if (pattern.kind !== 'ready' || pattern.session === undefined) return { ok: false, reason: 'pattern_off' };
  const s = pattern.session;
  const inside = members.every((m) => m.line >= s.lineStart && m.line < s.lineEnd);
  if (s.snippetId !== target.snippetId || s.canvasId !== target.canvasId || !inside) return { ok: false, reason: 'other_range' };
  return { ok: true, members };
}

export function describeUseAsSlotProblem(reason: UseAsSlotProblem): string {
  switch (reason) {
    case 'one_line':
      return 'A slot needs members on 2+ lines.';
    case 'pattern_off':
      return 'Pattern mode is not open on these lines (map them again to reopen it).';
    case 'pattern_loading':
      return 'Pattern mode is still finding slots.';
    case 'other_range':
      return 'Pattern mode is open on other lines (map these lines again to switch).';
  }
}
