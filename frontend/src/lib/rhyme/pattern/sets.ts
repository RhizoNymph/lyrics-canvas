/**
 * Ranked word sets (contract §4): one pick per slot, server-ranked. Tapping a set replaces the tuple
 * tray with its picks; "+ bank" adds its words to the word bank. See docs/features/web_rhyme_patterns.md.
 */
import type { PatternSet, PatternSuggestResponse } from '@/types/rhymePattern';
import type { TuplePick, TuplePicks } from './types';

/** The response's sets; the server leaves an empty list off the wire. */
export function setsOf(res: PatternSuggestResponse): readonly PatternSet[] {
  return res.sets ?? [];
}

/** The pick texts in slot order. */
export function setTexts(set: PatternSet): string[] {
  return set.picks.map((p) => p.candidate.text);
}

/** Whether a set holds a candidate (dismissing it drops the set). */
export function setHas(set: PatternSet, candidateId: string): boolean {
  return set.picks.some((p) => p.candidate.id === candidateId);
}

/** The tray for a tapped set (replacing the current one); picks of slots no longer edited are skipped. */
export function picksFromSet(set: PatternSet, slotIds: ReadonlySet<string>): TuplePicks {
  const out = new Map<string, TuplePick>();
  for (const p of set.picks) {
    if (slotIds.has(p.slot_id)) out.set(p.slot_id, { candidateId: p.candidate.id, text: p.candidate.text });
  }
  return out;
}

/** True when the tray holds exactly this set's picks (the row shows as chosen). */
export function isTraySet(set: PatternSet, picks: TuplePicks): boolean {
  if (picks.size !== set.picks.length) return false;
  return set.picks.every((p) => picks.get(p.slot_id)?.candidateId === p.candidate.id);
}
