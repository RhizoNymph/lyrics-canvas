import { create } from 'zustand';
import { browserStorage } from '@/lib/listMode/viewMode';
import { loadMatchSetting, saveMatchSetting } from '@/lib/rhyme/match';
import type { MatchSetting } from '@/lib/rhyme/match';
import type { MatchKind, PrefixMode } from '@/types/rhyme';

/**
 * The viewer's Rhyme | Prefix switch (with its Sound | Spelling sub-toggle), shared by the rhyme sidebar,
 * the pattern columns and the word bank's "rhymes with" view, and remembered in browser storage. The
 * views watch it and refetch from the first page when it changes.
 */
export interface RhymeMatchState {
  setting: MatchSetting;
  setMatch: (match: MatchKind) => void;
  /** The sub-toggle; remembered even while the switch is on rhyme. */
  setPrefixMode: (mode: PrefixMode) => void;
}

export const useRhymeMatchStore = create<RhymeMatchState>((set, get) => {
  const update = (next: MatchSetting) => {
    const cur = get().setting;
    if (next.match === cur.match && next.prefixMode === cur.prefixMode) return;
    set({ setting: next });
    // A failed write keeps the in-memory setting; it is logged by saveMatchSetting.
    saveMatchSetting(browserStorage(), next);
  };
  return {
    setting: loadMatchSetting(browserStorage()),
    setMatch: (match) => update({ ...get().setting, match }),
    setPrefixMode: (prefixMode) => update({ ...get().setting, prefixMode }),
  };
});

/** The current setting, for stores building requests outside React. */
export function currentMatch(): MatchSetting {
  return useRhymeMatchStore.getState().setting;
}
