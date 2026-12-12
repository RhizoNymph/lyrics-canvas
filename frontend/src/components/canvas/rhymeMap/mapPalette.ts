/**
 * The rhyme map's 24 group colours (`group.colour` 0..23), as theme tokens like the other palettes
 * (`rhymeColors.ts`, `tagStyles.ts` COLORS). Twelve hues in an interleaved order so neighbouring indexes
 * are far apart on the wheel; indexes 12..23 use the hues halfway between with a dashed underline, so the
 * two near hues of a pair still read differently. Each swatch is a translucent fill (the syllable text
 * stays the theme's text colour) plus an opaque underline. Tests check WCAG contrast in both themes.
 *
 * The app is dark-only today (index.html, the editor's #1c1c38), so the editor uses `EDITOR_MAP_THEME`;
 * the light tokens are ready for a light theme.
 */
export type MapTheme = 'dark' | 'light';

export const MAP_PALETTE_SIZE = 24;
export const EDITOR_MAP_THEME: MapTheme = 'dark';

export const MAP_THEME_TOKENS: Readonly<Record<MapTheme, { readonly background: string; readonly text: string }>> = {
  dark: { background: '#1c1c38', text: '#d0d0e8' },
  light: { background: '#ffffff', text: '#1f2937' },
};

/** Hue order (degrees): each neighbour at least 90 degrees away. */
const HUES = [0, 210, 120, 300, 60, 180, 30, 240, 150, 330, 90, 270] as const;

const LOOK: Readonly<Record<MapTheme, { fillS: number; fillL: number; alpha: number; lineS: number; lineL: number }>> = {
  dark: { fillS: 80, fillL: 58, alpha: 0.3, lineS: 85, lineL: 65 },
  light: { fillS: 85, fillL: 50, alpha: 0.2, lineS: 80, lineL: 30 },
};

/** Fill opacity factor for groups other than the focused one. */
const DIM = 0.35;

export interface MapSwatch {
  /** `rgba(...)` background of a member cell. */
  readonly fill: string;
  /** Opaque `rgb(...)` underline and chip colour. */
  readonly line: string;
  readonly lineStyle: 'solid' | 'dashed';
}

type Rgb = readonly [number, number, number];

function hslToRgb(h: number, s: number, l: number): Rgb {
  const sat = s / 100;
  const light = l / 100;
  const k = (n: number) => (n + h / 30) % 12;
  const a = sat * Math.min(light, 1 - light);
  const f = (n: number) => light - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)));
  return [Math.round(f(0) * 255), Math.round(f(8) * 255), Math.round(f(4) * 255)];
}

export function mapSwatch(colour: number, theme: MapTheme, dimmed = false): MapSwatch {
  const index = ((colour % MAP_PALETTE_SIZE) + MAP_PALETTE_SIZE) % MAP_PALETTE_SIZE;
  const tier = index < HUES.length ? 0 : 1;
  const hue = (HUES[index % HUES.length] + tier * 15) % 360;
  const look = LOOK[theme];
  const [r, g, b] = hslToRgb(hue, look.fillS, look.fillL);
  const [lr, lg, lb] = hslToRgb(hue, look.lineS, look.lineL);
  const alpha = Math.round(look.alpha * (dimmed ? DIM : 1) * 1000) / 1000;
  return { fill: `rgba(${r}, ${g}, ${b}, ${alpha})`, line: `rgb(${lr}, ${lg}, ${lb})`, lineStyle: tier === 0 ? 'solid' : 'dashed' };
}

// ---- Colour maths (used by the tests; exported so the palette's guarantees are checkable) ----

/** `#rrggbb`, `rgb(r, g, b)` or `rgba(r, g, b, a)` to RGB (alpha dropped). */
export function parseRgb(css: string): Rgb {
  if (css.startsWith('#')) return [parseInt(css.slice(1, 3), 16), parseInt(css.slice(3, 5), 16), parseInt(css.slice(5, 7), 16)];
  const parts = css.replace(/^rgba?\(|\)$/g, '').split(',').map((p) => Number(p.trim()));
  return [parts[0], parts[1], parts[2]];
}

/** An `rgba(...)` colour composited over an opaque background. */
export function overRgb(rgba: string, background: Rgb): Rgb {
  const parts = rgba.replace(/^rgba?\(|\)$/g, '').split(',').map((p) => Number(p.trim()));
  const alpha = parts.length > 3 ? parts[3] : 1;
  return [0, 1, 2].map((i) => Math.round(parts[i] * alpha + background[i] * (1 - alpha))) as unknown as Rgb;
}

function luminance([r, g, b]: Rgb): number {
  const lin = (c: number) => {
    const v = c / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
}

export function contrastRatio(a: Rgb, b: Rgb): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
