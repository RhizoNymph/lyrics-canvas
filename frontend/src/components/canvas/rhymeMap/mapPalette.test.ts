import { describe, it, expect } from 'vitest';
import { MAP_PALETTE_SIZE, MAP_THEME_TOKENS, contrastRatio, mapSwatch, overRgb, parseRgb } from './mapPalette';
import type { MapTheme } from './mapPalette';
import { MAP_MAX_GROUPS } from '@/types/rhymeMap';

const themes: MapTheme[] = ['dark', 'light'];

describe('map palette', () => {
  it('has one swatch per possible group colour', () => {
    expect(MAP_PALETTE_SIZE).toBe(MAP_MAX_GROUPS);
  });

  it('gives 24 distinct fills and underlines per theme', () => {
    for (const theme of themes) {
      const fills = new Set(Array.from({ length: 24 }, (_, i) => mapSwatch(i, theme).fill));
      const lines = new Set(Array.from({ length: 24 }, (_, i) => mapSwatch(i, theme).line));
      expect(fills.size).toBe(24);
      expect(lines.size).toBe(24);
    }
  });

  it('splits the 24 into two underline styles so near hues still differ', () => {
    expect(mapSwatch(0, 'dark').lineStyle).toBe('solid');
    expect(mapSwatch(11, 'dark').lineStyle).toBe('solid');
    expect(mapSwatch(12, 'dark').lineStyle).toBe('dashed');
    expect(mapSwatch(23, 'light').lineStyle).toBe('dashed');
  });

  it('keeps the syllable text readable on every fill (WCAG AA 4.5:1), dimmed or not, in both themes', () => {
    for (const theme of themes) {
      const { background, text } = MAP_THEME_TOKENS[theme];
      for (let i = 0; i < 24; i++) {
        for (const dimmed of [false, true]) {
          const fill = overRgb(mapSwatch(i, theme, dimmed).fill, parseRgb(background));
          expect(contrastRatio(parseRgb(text), fill), `${theme} #${i} dimmed=${dimmed}`).toBeGreaterThanOrEqual(4.5);
        }
      }
    }
  });

  it('keeps the underline visible against the background (3:1 for UI marks) in both themes', () => {
    for (const theme of themes) {
      const bg = parseRgb(MAP_THEME_TOKENS[theme].background);
      for (let i = 0; i < 24; i++) {
        expect(contrastRatio(parseRgb(mapSwatch(i, theme).line), bg), `${theme} #${i}`).toBeGreaterThanOrEqual(3);
      }
    }
  });

  it('wraps out-of-range indexes instead of failing', () => {
    expect(mapSwatch(24, 'dark')).toEqual(mapSwatch(0, 'dark'));
    expect(mapSwatch(-1, 'dark')).toEqual(mapSwatch(23, 'dark'));
  });
});
