import { create } from 'zustand';
import { rhymeMapApi } from '@/api/client';
import { editorBridge } from '@/components/canvas/editorBridge';
import { useCanvasStore } from './canvasStore';
import { useRhymePatternStore } from './rhymePatternStore';
import { useUIStore } from './uiStore';
import {
  DEFAULT_MAP_OPTIONS, RhymeMapError, buildMapRequest, describeMapRangeProblem, describeUseAsSlotProblem, toRhymeMapError,
  useAsSlotCheck, useAsSlotEdits,
} from '@/lib/rhyme/map';
import type { MapOptions, MapRangeCheck, MapStrength, MapTarget, RowRange } from '@/lib/rhyme/map';
import type { LineRange } from '@/lib/rhyme/pattern/types';
import type { MatchKind, PrefixMode } from '@/types/rhyme';
import type { RhymeMapResponse } from '@/types/rhymeMap';

/**
 * The rhyme map overlay of the inline editor (docs/features/web_rhyme_map.md). Lives beside the snippet, never
 * in it: closing the overlay or the editor drops it. While a request is in flight the previous map stays
 * visible (`previous`); the editor colours only lines whose cells still match the response.
 */
export type MapResult =
  | { readonly kind: 'loading'; readonly previous: RhymeMapResponse | null }
  | { readonly kind: 'ready'; readonly response: RhymeMapResponse }
  | { readonly kind: 'failed'; readonly error: RhymeMapError; readonly previous: RhymeMapResponse | null };

export type RhymeMapView =
  | { readonly kind: 'off' }
  | {
      readonly kind: 'open';
      readonly target: MapTarget;
      /** Editor rows the map was asked for (blank rows included). */
      readonly rows: RowRange;
      readonly result: MapResult;
      /** The tapped chip: its group is highlighted and its members listed. */
      readonly focusedGroupId: string | null;
    };

export type OpenMapView = Extract<RhymeMapView, { kind: 'open' }>;

/** A valid map range from `mapRangeFor`. */
export type MapRange = Extract<MapRangeCheck, { ok: true }>;

export interface RhymeMapState {
  view: RhymeMapView;
  /** Rhyme | Prefix, Sound | Spelling and strength; kept across overlays. */
  options: MapOptions;
  /** What "Use as slot" did, or why it was refused. */
  notice: string | null;

  /** Map lines of a snippet on the open canvas (after saving its open editor); 2+ wordy lines also open Pattern mode. */
  open: (snippetId: string, range: MapRange) => void;
  close: () => void;
  /** Map again after an edit: on the new range, or on the same lines with null. A refused range fails locally. */
  rerun: (range: MapRangeCheck | null) => void;
  setMatch: (match: MatchKind) => void;
  setPrefixMode: (mode: PrefixMode) => void;
  setStrength: (strength: MapStrength) => void;
  /** Tap a chip: focus its group, or unfocus it when it is already focused (null unfocuses). */
  focusGroup: (groupId: string | null) => void;
  /** Add the group's last member on each line as a pattern slot; returns the refusal message, or null. */
  useAsSlot: (groupId: string) => string | null;
  clearNotice: () => void;
}

/** A response is applied only if no newer request started since (or the overlay closed). */
let requestSeq = 0;

export function mapResponseOf(result: MapResult): RhymeMapResponse | null {
  return result.kind === 'ready' ? result.response : result.previous;
}

async function saveEditor(snippetId: string): Promise<void> {
  const bridge = editorBridge(snippetId);
  if (bridge === null) return;
  try {
    await bridge.flush();
  } catch (err) {
    throw new RhymeMapError('save_failed', err instanceof Error ? err.message : String(err));
  }
}

export const useRhymeMapStore = create<RhymeMapState>((set, get) => {
  const openView = (): OpenMapView | null => {
    const { view } = get();
    return view.kind === 'open' ? view : null;
  };

  /** Save the editor, then map; `afterSave` runs once the server has the edits (Pattern mode detects then). */
  const run = async (afterSave?: () => void) => {
    const seq = ++requestSeq;
    const v = openView();
    if (v === null) return;
    set({ view: { ...v, result: { kind: 'loading', previous: mapResponseOf(v.result) } } });
    try {
      await saveEditor(v.target.snippetId);
      if (seq !== requestSeq) return;
      afterSave?.();
      const response = await rhymeMapApi.map(buildMapRequest(v.target, get().options));
      const cur = openView();
      if (seq !== requestSeq || cur === null) return;
      const focus = cur.focusedGroupId !== null && response.groups.some((g) => g.id === cur.focusedGroupId) ? cur.focusedGroupId : null;
      set({ view: { ...cur, result: { kind: 'ready', response }, focusedGroupId: focus } });
    } catch (err) {
      const cur = openView();
      if (seq !== requestSeq || cur === null) return;
      set({ view: { ...cur, result: { kind: 'failed', error: toRhymeMapError(err), previous: mapResponseOf(cur.result) } } });
    }
  };

  const setOptions = (patch: Partial<MapOptions>) => {
    set({ options: { ...get().options, ...patch } });
    if (openView() !== null) void run();
  };

  return {
    view: { kind: 'off' },
    options: DEFAULT_MAP_OPTIONS,
    notice: null,

    open: (snippetId, range) => {
      const canvasId = useCanvasStore.getState().canvasId;
      if (!canvasId) return;
      const target: MapTarget = { canvasId, snippetId, lineStart: range.range.lineStart, lineEnd: range.range.lineEnd };
      set({ view: { kind: 'open', target, rows: range.rows, result: { kind: 'loading', previous: null }, focusedGroupId: null }, notice: null });
      let afterSave: (() => void) | undefined;
      if (range.patternRange) {
        // Open the sidebar now (it mounts before the save answers); detect once the server has the edits.
        useUIStore.getState().openRhymeSidebar();
        const lines: LineRange = range.range;
        afterSave = () => useRhymePatternStore.getState().enter(snippetId, lines);
      }
      void run(afterSave);
    },

    close: () => {
      requestSeq++;
      set({ view: { kind: 'off' }, notice: null });
    },

    rerun: (range) => {
      const v = openView();
      if (v === null) return;
      if (range === null) {
        void run();
        return;
      }
      if (!range.ok) {
        requestSeq++;
        const error = new RhymeMapError('range_invalid', describeMapRangeProblem(range.reason));
        set({ view: { ...v, result: { kind: 'failed', error, previous: mapResponseOf(v.result) } } });
        return;
      }
      const target: MapTarget = { ...v.target, lineStart: range.range.lineStart, lineEnd: range.range.lineEnd };
      set({ view: { ...v, target, rows: range.rows } });
      void run();
    },

    setMatch: (match) => setOptions({ match }),
    setPrefixMode: (prefixMode) => setOptions({ prefixMode }),
    setStrength: (strength) => setOptions({ strength }),

    focusGroup: (groupId) => {
      const v = openView();
      if (v === null) return;
      set({ view: { ...v, focusedGroupId: groupId === null || groupId === v.focusedGroupId ? null : groupId } });
    },

    useAsSlot: (groupId) => {
      const v = openView();
      const group = v === null ? undefined : mapResponseOf(v.result)?.groups.find((g) => g.id === groupId);
      const refuse = (notice: string) => {
        set({ notice });
        return notice;
      };
      if (v === null || group === undefined) return refuse('That group is gone.');
      const pattern = useRhymePatternStore.getState();
      const check = useAsSlotCheck(group, pattern.view, v.target);
      if (!check.ok) return refuse(describeUseAsSlotProblem(check.reason));
      const pv = pattern.view;
      if (pv.kind !== 'ready') return refuse(describeUseAsSlotProblem('pattern_off'));
      const refused = pattern.editAll(useAsSlotEdits(pv.edit, check.members));
      if (refused !== null) return refuse(refused);
      const words = check.members.map((m) => group.members.find((x) => x.line_index === m.line && x.word_start === m.start)?.text ?? '');
      set({ notice: `Added slot from ${words.map((w) => `"${w}"`).join(', ')}.` });
      return null;
    },

    clearNotice: () => set({ notice: null }),
  };
});
