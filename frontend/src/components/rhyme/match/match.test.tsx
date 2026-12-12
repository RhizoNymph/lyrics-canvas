import { describe, it, expect } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MatchSwitchView } from './MatchSwitch';
import PrefixText from './PrefixText';
import CandidateRow from '../CandidateRow';
import PatternCandidateRow from '../pattern/PatternCandidateRow';
import SlotColumns from '../pattern/SlotColumns';
import { RhythmFitToggleView } from '../rhythm/RhythmFitToggle';
import { rhythmToggleShown } from './MatchSwitch';
import { pcand, pslot } from '@/lib/rhyme/pattern/fixtures';
import { EMPTY_PICKS, slotViews } from '@/lib/rhyme/pattern';
import type { SlotEditState } from '@/lib/rhyme/pattern';

const noop = () => undefined;

function switchHtml(match: 'rhyme' | 'prefix', prefixMode: 'sound' | 'spelling') {
  return renderToStaticMarkup(<MatchSwitchView setting={{ match, prefixMode }} onMatch={noop} onPrefixMode={noop} />);
}

/** The button for `label` in rendered markup. */
function button(html: string, label: string): string {
  const m = html.match(new RegExp(`<button[^>]*>${label}</button>`));
  if (m === null) throw new Error(`no ${label} button`);
  return m[0];
}

describe('MatchSwitchView', () => {
  it('renders the Rhyme | Prefix radio group with the current choice checked', () => {
    const html = switchHtml('rhyme', 'sound');
    expect(html).toContain('aria-label="Match"');
    expect(button(html, 'Rhyme')).toContain('aria-checked="true"');
    expect(button(html, 'Prefix')).toContain('aria-checked="false"');
  });

  it('disables the Sound | Spelling sub-toggle in rhyme mode', () => {
    const html = switchHtml('rhyme', 'spelling');
    expect(html).toContain('aria-label="Prefix by"');
    expect(button(html, 'Sound')).toContain('disabled=""');
    expect(button(html, 'Spelling')).toContain('disabled=""');
  });

  it('enables the sub-toggle in prefix mode with the remembered mode checked', () => {
    const html = switchHtml('prefix', 'spelling');
    expect(button(html, 'Prefix')).toContain('aria-checked="true"');
    expect(button(html, 'Sound')).not.toContain('disabled');
    expect(button(html, 'Spelling')).toContain('aria-checked="true"');
    expect(button(html, 'Sound')).toContain('aria-checked="false"');
  });
});

describe('rhythmToggleShown', () => {
  it('hides Fit rhythm in prefix mode (the server ignores it there)', () => {
    expect(rhythmToggleShown({ match: 'rhyme', prefixMode: 'spelling' })).toBe(true);
    expect(rhythmToggleShown({ match: 'prefix', prefixMode: 'sound' })).toBe(false);
    // The view itself is unchanged.
    expect(renderToStaticMarkup(<RhythmFitToggleView on={false} onChange={noop} />)).toContain('Fit rhythm');
  });
});

describe('PrefixText', () => {
  it('highlights the shared leading letters', () => {
    const html = renderToStaticMarkup(<PrefixText text="confidant" letters={7} />);
    expect(html).toContain('<mark data-prefix="7"');
    expect(html).toContain('>confida</mark>nt');
  });

  it('renders plain text without prefix letters', () => {
    expect(renderToStaticMarkup(<PrefixText text="confidant" letters={null} />)).toBe('confidant');
    expect(renderToStaticMarkup(<PrefixText text="confidant" letters={undefined} />)).toBe('confidant');
    expect(renderToStaticMarkup(<PrefixText text="confidant" letters={0} />)).toBe('confidant');
  });
});

describe('rows with prefix_letters', () => {
  it('the sidebar row highlights the spelling prefix', () => {
    const c = pcand('dict:a', 'confidant', 0.8, { prefix_letters: 4 });
    const html = renderToStaticMarkup(
      <CandidateRow candidate={c} anchor={undefined} hasSlot={false} expanded={false} onToggle={noop} onChain={noop} onMaterialize={noop} onDismiss={noop} />,
    );
    expect(html).toContain('>conf</mark>idant');
  });

  it('a rhyme row (no prefix_letters) has no highlight', () => {
    const c = pcand('dict:a', 'confidant', 0.8);
    const html = renderToStaticMarkup(
      <CandidateRow candidate={c} anchor={undefined} hasSlot={false} expanded={false} onToggle={noop} onChain={noop} onMaterialize={noop} onDismiss={noop} />,
    );
    expect(html).not.toContain('<mark');
  });

  it('the pattern row highlights the spelling prefix', () => {
    const c = pcand('dict:a', 'steadfast', 0.8, { prefix_letters: 5 });
    const html = renderToStaticMarkup(<PatternCandidateRow candidate={c} picked={false} colour="#fff" onPick={noop} onDismiss={noop} />);
    expect(html).toContain('>stead</mark>fast');
  });
});

describe('SlotColumns empty message', () => {
  const edit: SlotEditState = {
    lines: [{ line: 0, wordCount: 2 }, { line: 1, wordCount: 2 }],
    slots: [{ id: 's0', on: true, members: [{ line: 0, start: 0, end: 1 }, { line: 1, start: 0, end: 1 }] }],
    nextUserId: 0,
  };
  const views = slotViews(edit, new Map([['s0', pslot('s0', [[0, 0, 1], [1, 0, 1]])]]));
  const columns = new Map([['s0', { slot: pslot('s0', [[0, 0, 1], [1, 0, 1]]), candidates: [], total: 0, offset: 0 }]]);
  const render = (prefix?: boolean) =>
    renderToStaticMarkup(
      <SlotColumns slots={views} columns={columns} picks={EMPTY_PICKS} paging={new Set()} loading={false} onPick={noop} onDismiss={noop} onMore={noop} prefix={prefix} />,
    );

  it('says "rhymes" in rhyme mode and "shares a prefix" in prefix mode', () => {
    expect(render()).toContain('Nothing rhymes with every member at this score.');
    expect(render(true)).toContain('Nothing shares a prefix with every member at this score.');
  });
});
