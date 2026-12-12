/**
 * "Rhymes in these lines" shortcut, matched on the physical key (`code`) like the other editor chords.
 * Ctrl/Cmd+Shift+M is the contract's shortcut; Chrome uses it for the profile menu and Firefox for
 * Responsive Design Mode, which may not reach the page, so Alt+Shift+M (no browser binding, unused in the
 * app) is accepted too. Neither collides with the app's Ctrl/Cmd+Shift+L/V/H/W/B or Alt+Shift+R/W.
 */
import type { KeyLike } from '@/lib/voice/keys';

export const RHYME_MAP_SHORTCUT_LABEL = 'Ctrl+Shift+M or Alt+Shift+M';

export function isRhymeMapShortcut(e: KeyLike): boolean {
  if (e.code !== 'KeyM' || !e.shiftKey || e.repeat) return false;
  const ctrl = e.ctrlKey || e.metaKey;
  return (ctrl && !e.altKey) || (e.altKey && !ctrl);
}
