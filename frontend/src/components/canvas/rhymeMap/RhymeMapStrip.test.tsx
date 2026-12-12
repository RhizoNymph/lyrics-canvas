import { describe, it, expect } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { RhymeMapStripView, emptyMapMessage } from './RhymeMapStrip';
import type { MapStripActions } from './RhymeMapStrip';
import type { OpenMapView } from '@/stores/rhymeMapStore';
import { RhymeMapError } from '@/lib/rhyme/map/errors';
import { DEFAULT_MAP_OPTIONS } from '@/lib/rhyme/map/options';
import { mgroup, mmember, mresponse } from '@/lib/rhyme/map/fixtures';
import type { UseAsSlotCheck } from '@/lib/rhyme/map';

const noop = () => undefined;
const actions: MapStripActions = { close: noop, setMatch: noop, setPrefixMode: noop, setStrength: noop, focusGroup: noop, useAsSlot: noop };
const target = { canvasId: 'c1', snippetId: 'sn', lineStart: 0, lineEnd: 2 };
const groups = [
  mgroup(0, [mmember(0, 3, 4, [3], 'steady'), mmember(1, 3, 4, [3], 'ready')], { label: 'EH-D-IY', band: 'perfect' }),
  mgroup(1, [mmember(0, 6, 7, [6], 'beat'), mmember(0, 8, 9, [8], 'street')], { label: 'IY-T', band: 'near' }),
];
const response = mresponse(0, ['a', 'b'], groups);

function view(over: Partial<OpenMapView> = {}): OpenMapView {
  return { kind: 'open', target, rows: { rowStart: 0, rowEnd: 2 }, result: { kind: 'ready', response }, focusedGroupId: null, ...over };
}

const render = (v: OpenMapView, options = DEFAULT_MAP_OPTIONS, slotCheck: (g: unknown) => UseAsSlotCheck = () => ({ ok: true, members: [] }), notice: string | null = null) =>
  renderToStaticMarkup(<RhymeMapStripView view={v} options={options} notice={notice} scale={1} slotCheck={slotCheck} actions={actions} />);

describe('RhymeMapStripView', () => {
  it('shows the range, the toggles and one chip per group with label, count and band', () => {
    const html = render(view());
    expect(html).toContain('Rhyme map · lines 1–2');
    expect(html).toContain('aria-label="Match"');
    expect(html).toContain('aria-label="Strength"');
    expect(html).not.toContain('aria-label="Prefix by"');
    expect(html).toContain('data-group-id="g0"');
    expect(html).toContain('EH-D-IY');
    expect(html).toContain('×2');
    expect(html).toContain('aria-label="Perfect"');
    expect(html).toContain('aria-label="Near"');
    expect(html).not.toContain('Use as slot');
  });

  it('shows Sound | Spelling only in prefix mode, and hides strength for spelling', () => {
    expect(render(view(), { ...DEFAULT_MAP_OPTIONS, match: 'prefix' })).toContain('aria-label="Prefix by"');
    const spelling = render(view(), { ...DEFAULT_MAP_OPTIONS, match: 'prefix', prefixMode: 'spelling' });
    expect(spelling).toContain('aria-label="Prefix by"');
    expect(spelling).not.toContain('aria-label="Strength"');
  });

  it('a focused chip lists its members by line with Use as slot', () => {
    const html = render(view({ focusedGroupId: 'g0' }));
    expect(html).toContain('data-focused-group="g0"');
    expect(html).toMatch(/L1<\/span> steady/);
    expect(html).toMatch(/L2<\/span> ready/);
    expect(html).toContain('Use as slot');
    expect(html).not.toMatch(/disabled=""[^>]*>Use as slot/);
  });

  it('disables Use as slot with the reason', () => {
    const html = render(view({ focusedGroupId: 'g1' }), DEFAULT_MAP_OPTIONS, () => ({ ok: false, reason: 'one_line' }));
    expect(html).toMatch(/disabled=""[^>]*title="A slot needs members on 2\+ lines\."/);
  });

  it('keeps the previous chips while loading and shows failures', () => {
    const loading = render(view({ result: { kind: 'loading', previous: response } }));
    expect(loading).toContain('Mapping…');
    expect(loading).toContain('data-group-id="g1"');
    const failed = render(view({ result: { kind: 'failed', error: new RhymeMapError('network', 'x'), previous: null } }));
    expect(failed).toContain('Rhyme map failed: could not reach the server.');
    expect(failed).not.toContain('data-group-id');
  });

  it('explains an empty map and shows the slot notice', () => {
    const html = render(view({ target: { ...target, lineEnd: 1 }, result: { kind: 'ready', response: { ...response, groups: [] } } }), DEFAULT_MAP_OPTIONS, undefined, 'Added slot.');
    expect(html).toContain('Rhyme map · line 1');
    expect(html).toContain('No rhymes in these lines.');
    expect(html).toContain('Added slot.');
  });
});

describe('emptyMapMessage', () => {
  it('names the mode', () => {
    expect(emptyMapMessage({ ...DEFAULT_MAP_OPTIONS, strength: 'perfect' })).toBe('No rhymes at this strength; try a weaker one.');
    expect(emptyMapMessage({ ...DEFAULT_MAP_OPTIONS, match: 'prefix' })).toBe('No words share a first syllable here.');
    expect(emptyMapMessage({ ...DEFAULT_MAP_OPTIONS, match: 'prefix', prefixMode: 'spelling' })).toBe('No words share leading letters here.');
  });
});
