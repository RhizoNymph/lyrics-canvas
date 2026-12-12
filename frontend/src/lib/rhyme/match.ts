/**
 * Rhyme | Prefix matching for the rhyme lists (docs/features/rhyme_map.md#match-options): the viewer's
 * choice, the request fields it sends (only the ones that differ from the server defaults), how a
 * response's echo reads, and the spelling-prefix highlight. The choice is remembered per viewer in
 * browser storage, shared by the rhyme sidebar, the pattern columns and the word bank.
 * See docs/features/web_rhyme_patterns.md ("Rhyme | Prefix").
 */
import type { KeyValueStorage } from '@/lib/listMode/viewMode';
import { DEFAULT_MATCH, DEFAULT_PREFIX_MODE, MATCH_KINDS, PREFIX_MODES } from '@/types/rhyme';
import type { MatchEcho, MatchKind, MatchOptions, PrefixMode } from '@/types/rhyme';

/**
 * The switch position. `prefixMode` is the Sound | Spelling sub-toggle: it only applies with
 * `match: 'prefix'`, but is remembered while in rhyme so switching back restores it.
 */
export interface MatchSetting {
  readonly match: MatchKind;
  readonly prefixMode: PrefixMode;
}

export const DEFAULT_MATCH_SETTING: MatchSetting = { match: DEFAULT_MATCH, prefixMode: DEFAULT_PREFIX_MODE };

export const MATCH_LABELS: Readonly<Record<MatchKind, string>> = { rhyme: 'Rhyme', prefix: 'Prefix' };
export const PREFIX_MODE_LABELS: Readonly<Record<PrefixMode, string>> = { sound: 'Sound', spelling: 'Spelling' };

export function isPrefix(s: MatchSetting): boolean {
  return s.match === 'prefix';
}

export function isSpelling(s: MatchSetting): boolean {
  return s.match === 'prefix' && s.prefixMode === 'spelling';
}

/** Whether two settings ask the server the same thing (the remembered prefix mode is moot in rhyme). */
export function sameMatch(a: MatchSetting, b: MatchSetting): boolean {
  if (a.match !== b.match) return false;
  return a.match === 'rhyme' || a.prefixMode === b.prefixMode;
}

/**
 * Request fields for a setting; absent = rhyme. Defaults stay off the wire, so a rhyme request is
 * byte-identical to the one sent before the switch existed. `min_prefix_letters` is never sent (the UI
 * has no control for it; the server default is 3).
 */
export function matchFields(setting: MatchSetting | undefined): Pick<MatchOptions, 'match' | 'prefix_mode'> {
  if (setting === undefined || setting.match === 'rhyme') return {};
  return setting.prefixMode === 'spelling' ? { match: 'prefix', prefix_mode: 'spelling' } : { match: 'prefix' };
}

/** The match a response says it applied; the server leaves defaults off the wire. */
export function appliedMatch(echo: MatchEcho): MatchSetting {
  return { match: echo.match ?? DEFAULT_MATCH, prefixMode: echo.prefix_mode ?? DEFAULT_PREFIX_MODE };
}

/** The word bank "rhymes with" view title. */
export function matchTitle(s: MatchSetting): string {
  return isPrefix(s) ? 'Shares a prefix with' : 'Rhymes with';
}

/** A candidate's text split at its shared spelling prefix. */
export interface PrefixSplit {
  readonly lead: string;
  readonly rest: string;
}

const LETTER = /\p{L}/u;

/**
 * Split `text` after its first `letters` letters (counted like the server's `spelling_letters`: only
 * letters count; apostrophes, hyphens and spaces are skipped). Null when there is nothing to highlight.
 */
export function prefixSplit(text: string, letters: number | null | undefined): PrefixSplit | null {
  if (letters === null || letters === undefined || !Number.isFinite(letters) || letters <= 0) return null;
  const chars = Array.from(text);
  let seen = 0;
  let end = 0;
  for (let i = 0; i < chars.length && seen < letters; i++) {
    if (LETTER.test(chars[i])) {
      seen += 1;
      end = i + 1;
    }
  }
  if (seen === 0) return null;
  return { lead: chars.slice(0, end).join(''), rest: chars.slice(end).join('') };
}

// ---- Per-viewer persistence ----

export const MATCH_STORAGE_KEY = 'lyrics-canvas.rhymeMatch';

export type MatchStorageError = { kind: 'unavailable' } | { kind: 'write_failed'; cause: unknown };
export type SaveMatchResult = { ok: true } | { ok: false; error: MatchStorageError };

function isMatchKind(v: unknown): v is MatchKind {
  return typeof v === 'string' && (MATCH_KINDS as readonly string[]).includes(v);
}

function isPrefixMode(v: unknown): v is PrefixMode {
  return typeof v === 'string' && (PREFIX_MODES as readonly string[]).includes(v);
}

export function parseMatchSetting(raw: string | null): MatchSetting | null {
  if (raw === null) return null;
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    // Not JSON: an old or foreign value under the key; the caller falls back to the default.
    return null;
  }
  if (typeof value !== 'object' || value === null) return null;
  const { match, prefixMode } = value as { match?: unknown; prefixMode?: unknown };
  return isMatchKind(match) && isPrefixMode(prefixMode) ? { match, prefixMode } : null;
}

export function loadMatchSetting(storage: KeyValueStorage | null): MatchSetting {
  if (storage === null) return DEFAULT_MATCH_SETTING;
  let raw: string | null;
  try {
    raw = storage.getItem(MATCH_STORAGE_KEY);
  } catch (error) {
    console.warn('rhyme match: read failed, using default', { key: MATCH_STORAGE_KEY, error });
    return DEFAULT_MATCH_SETTING;
  }
  return parseMatchSetting(raw) ?? DEFAULT_MATCH_SETTING;
}

export function saveMatchSetting(storage: KeyValueStorage | null, setting: MatchSetting): SaveMatchResult {
  if (storage === null) return { ok: false, error: { kind: 'unavailable' } };
  try {
    storage.setItem(MATCH_STORAGE_KEY, JSON.stringify({ match: setting.match, prefixMode: setting.prefixMode }));
    return { ok: true };
  } catch (cause) {
    console.warn('rhyme match: write failed', { key: MATCH_STORAGE_KEY, match: setting.match, prefixMode: setting.prefixMode, error: cause });
    return { ok: false, error: { kind: 'write_failed', cause } };
  }
}
