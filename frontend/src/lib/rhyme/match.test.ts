import { describe, it, expect, vi } from 'vitest';
import {
  DEFAULT_MATCH_SETTING, MATCH_LABELS, MATCH_STORAGE_KEY, PREFIX_MODE_LABELS, appliedMatch, isPrefix, isSpelling, loadMatchSetting,
  matchFields, matchTitle, parseMatchSetting, prefixSplit, saveMatchSetting, sameMatch,
} from './match';
import type { MatchSetting } from './match';
import type { KeyValueStorage } from '@/lib/listMode/viewMode';

function memoryStorage(initial: Record<string, string> = {}): KeyValueStorage & { data: Record<string, string> } {
  const data = { ...initial };
  return {
    data,
    getItem: (k) => (k in data ? data[k] : null),
    setItem: (k, v) => {
      data[k] = v;
    },
  };
}

const throwing: KeyValueStorage = {
  getItem: () => {
    throw new Error('denied');
  },
  setItem: () => {
    throw new Error('denied');
  },
};

const rhyme: MatchSetting = { match: 'rhyme', prefixMode: 'sound' };
const rhymeRememberingSpelling: MatchSetting = { match: 'rhyme', prefixMode: 'spelling' };
const sound: MatchSetting = { match: 'prefix', prefixMode: 'sound' };
const spelling: MatchSetting = { match: 'prefix', prefixMode: 'spelling' };

describe('matchFields', () => {
  it('sends nothing for rhyme, whatever prefix mode is remembered', () => {
    expect(matchFields(rhyme)).toEqual({});
    expect(matchFields(rhymeRememberingSpelling)).toEqual({});
    expect(matchFields(DEFAULT_MATCH_SETTING)).toEqual({});
  });

  it('sends match only for sound prefix (prefix_mode sound is the default)', () => {
    expect(matchFields(sound)).toEqual({ match: 'prefix' });
  });

  it('sends match and prefix_mode for spelling, never min_prefix_letters (the default 3)', () => {
    expect(matchFields(spelling)).toEqual({ match: 'prefix', prefix_mode: 'spelling' });
    expect('min_prefix_letters' in matchFields(spelling)).toBe(false);
  });

  it('treats an absent setting as rhyme', () => {
    expect(matchFields(undefined)).toEqual({});
  });
});

describe('predicates and titles', () => {
  it('isPrefix / isSpelling', () => {
    expect(isPrefix(rhyme)).toBe(false);
    expect(isPrefix(sound)).toBe(true);
    expect(isSpelling(rhymeRememberingSpelling)).toBe(false);
    expect(isSpelling(sound)).toBe(false);
    expect(isSpelling(spelling)).toBe(true);
  });

  it('sameMatch ignores the remembered prefix mode while in rhyme', () => {
    expect(sameMatch(rhyme, rhymeRememberingSpelling)).toBe(true);
    expect(sameMatch(sound, spelling)).toBe(false);
    expect(sameMatch(sound, { match: 'prefix', prefixMode: 'sound' })).toBe(true);
    expect(sameMatch(rhyme, sound)).toBe(false);
  });

  it('labels and the word bank title', () => {
    expect(MATCH_LABELS).toEqual({ rhyme: 'Rhyme', prefix: 'Prefix' });
    expect(PREFIX_MODE_LABELS).toEqual({ sound: 'Sound', spelling: 'Spelling' });
    expect(matchTitle(rhyme)).toBe('Rhymes with');
    expect(matchTitle(sound)).toBe('Shares a prefix with');
    expect(matchTitle(spelling)).toBe('Shares a prefix with');
  });
});

describe('appliedMatch', () => {
  it('reads absent echo fields as the defaults', () => {
    expect(appliedMatch({})).toEqual({ match: 'rhyme', prefixMode: 'sound' });
    expect(appliedMatch({ match: 'prefix' })).toEqual({ match: 'prefix', prefixMode: 'sound' });
    expect(appliedMatch({ match: 'prefix', prefix_mode: 'spelling' })).toEqual(spelling);
  });
});

describe('prefixSplit', () => {
  it('splits off the first n letters', () => {
    expect(prefixSplit('confidence', 4)).toEqual({ lead: 'conf', rest: 'idence' });
  });

  it('skips apostrophes, hyphens and spaces when counting letters', () => {
    expect(prefixSplit("rock'n roll", 5)).toEqual({ lead: "rock'n", rest: ' roll' });
    expect(prefixSplit('re-entry', 4)).toEqual({ lead: 're-en', rest: 'try' });
    expect(prefixSplit('door hinge', 5)).toEqual({ lead: 'door h', rest: 'inge' });
  });

  it('does not swallow trailing non-letters after the last counted letter', () => {
    expect(prefixSplit("can't", 3)).toEqual({ lead: 'can', rest: "'t" });
  });

  it('counts other Unicode letters', () => {
    expect(prefixSplit('café au lait', 4)).toEqual({ lead: 'café', rest: ' au lait' });
  });

  it('covers the whole text when it has no more letters', () => {
    expect(prefixSplit('con', 5)).toEqual({ lead: 'con', rest: '' });
  });

  it('returns null with nothing to highlight', () => {
    expect(prefixSplit('confidence', 0)).toBeNull();
    expect(prefixSplit('confidence', null)).toBeNull();
    expect(prefixSplit('confidence', undefined)).toBeNull();
    expect(prefixSplit('confidence', -2)).toBeNull();
    expect(prefixSplit('confidence', Number.NaN)).toBeNull();
    expect(prefixSplit("'--", 2)).toBeNull();
    expect(prefixSplit('', 3)).toBeNull();
  });
});

describe('persistence', () => {
  it('parses only well-formed settings', () => {
    expect(parseMatchSetting(JSON.stringify(spelling))).toEqual(spelling);
    expect(parseMatchSetting(JSON.stringify(rhymeRememberingSpelling))).toEqual(rhymeRememberingSpelling);
    expect(parseMatchSetting(null)).toBeNull();
    expect(parseMatchSetting('prefix')).toBeNull();
    expect(parseMatchSetting('{')).toBeNull();
    expect(parseMatchSetting(JSON.stringify({ match: 'prefix', prefixMode: 'smell' }))).toBeNull();
    expect(parseMatchSetting(JSON.stringify({ match: 'tail', prefixMode: 'sound' }))).toBeNull();
    expect(parseMatchSetting('null')).toBeNull();
    expect(parseMatchSetting('[]')).toBeNull();
  });

  it('loads a stored setting, defaults otherwise', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    expect(loadMatchSetting(memoryStorage({ [MATCH_STORAGE_KEY]: JSON.stringify(sound) }))).toEqual(sound);
    expect(loadMatchSetting(memoryStorage())).toEqual(DEFAULT_MATCH_SETTING);
    expect(loadMatchSetting(memoryStorage({ [MATCH_STORAGE_KEY]: 'garbage' }))).toEqual(DEFAULT_MATCH_SETTING);
    expect(loadMatchSetting(null)).toEqual(DEFAULT_MATCH_SETTING);
    expect(loadMatchSetting(throwing)).toEqual(DEFAULT_MATCH_SETTING);
    expect(DEFAULT_MATCH_SETTING).toEqual(rhyme);
  });

  it('saves under its own key and reports typed failures', () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const s = memoryStorage();
    expect(saveMatchSetting(s, spelling)).toEqual({ ok: true });
    expect(JSON.parse(s.data[MATCH_STORAGE_KEY])).toEqual(spelling);
    expect(MATCH_STORAGE_KEY).toBe('lyrics-canvas.rhymeMatch');
    expect(saveMatchSetting(null, spelling)).toEqual({ ok: false, error: { kind: 'unavailable' } });
    expect(saveMatchSetting(throwing, spelling)).toMatchObject({ ok: false, error: { kind: 'write_failed' } });
  });
});
