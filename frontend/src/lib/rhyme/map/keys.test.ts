import { describe, it, expect } from 'vitest';
import { isRhymeMapShortcut } from './keys';
import { isAddSelectionShortcut, isWordBankShortcut } from '@/lib/wordBank/keys';
import { isRecordShortcut } from '@/lib/voice/keys';

const key = (over: Partial<{ code: string; key: string; altKey: boolean; shiftKey: boolean; ctrlKey: boolean; metaKey: boolean; repeat: boolean }>) => ({
  code: 'KeyM', key: 'M', altKey: false, shiftKey: true, ctrlKey: false, metaKey: false, repeat: false, ...over,
});

describe('isRhymeMapShortcut', () => {
  it('matches Ctrl+Shift+M, Cmd+Shift+M and Alt+Shift+M (Option changes key on macOS, so code is used)', () => {
    expect(isRhymeMapShortcut(key({ ctrlKey: true }))).toBe(true);
    expect(isRhymeMapShortcut(key({ metaKey: true }))).toBe(true);
    expect(isRhymeMapShortcut(key({ altKey: true, key: 'Â' }))).toBe(true);
  });

  it('rejects other chords and repeats', () => {
    expect(isRhymeMapShortcut(key({}))).toBe(false);
    expect(isRhymeMapShortcut(key({ ctrlKey: true, shiftKey: false }))).toBe(false);
    expect(isRhymeMapShortcut(key({ ctrlKey: true, altKey: true }))).toBe(false);
    expect(isRhymeMapShortcut(key({ ctrlKey: true, repeat: true }))).toBe(false);
    expect(isRhymeMapShortcut(key({ ctrlKey: true, code: 'KeyN' }))).toBe(false);
  });

  it('does not collide with the app shortcuts that work while typing', () => {
    for (const e of [key({ ctrlKey: true }), key({ altKey: true })]) {
      expect(isWordBankShortcut(e)).toBe(false);
      expect(isAddSelectionShortcut(e)).toBe(false);
      expect(isRecordShortcut(e)).toBe(false);
    }
  });
});
