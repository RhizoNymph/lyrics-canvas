/**
 * The inline editor's selection menu entries: "Add to word bank" for a text selection, and "Rhymes in these
 * lines" for any selection touching lines (disabled, with the reason, when the lines cannot be mapped).
 */
import type { EditorMenuItem } from '@/components/wordBank/EditorBankMenu';
import { ADD_SELECTION_SHORTCUT_LABEL } from '@/lib/wordBank/keys';
import { RHYME_MAP_SHORTCUT_LABEL, describeMapRangeProblem } from '@/lib/rhyme/map';
import type { MapRangeCheck } from '@/lib/rhyme/map';
import type { MapRange } from '@/stores/rhymeMapStore';

export const RHYME_MAP_ACTION_LABEL = 'Rhymes in these lines';

export interface SelectionMenuInput {
  /** The selected text of the active row's input; null for cell / row selections. */
  readonly text: string | null;
  /** The map range of the selection; null when nothing selected touches a line. */
  readonly map: MapRangeCheck | null;
  readonly addToBank: (text: string) => void;
  readonly openMap: (range: MapRange) => void;
}

export function selectionMenuItems({ text, map, addToBank, openMap }: SelectionMenuInput): EditorMenuItem[] {
  const items: EditorMenuItem[] = [];
  if (text !== null && text.trim() !== '') {
    items.push({ key: 'bank', label: 'Add to word bank', shortcut: ADD_SELECTION_SHORTCUT_LABEL, onSelect: () => addToBank(text) });
  }
  if (map !== null) {
    items.push({
      key: 'rhyme-map',
      label: RHYME_MAP_ACTION_LABEL,
      shortcut: RHYME_MAP_SHORTCUT_LABEL,
      onSelect: () => {
        if (map.ok) openMap(map);
      },
      disabled: map.ok ? null : describeMapRangeProblem(map.reason),
    });
  }
  return items;
}
