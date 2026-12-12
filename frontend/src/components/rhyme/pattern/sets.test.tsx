import { describe, it, expect } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import SetsList, { setScoreLabel } from './SetsList';
import { PatternPanelView } from './PatternPanel';
import type { PanelActions, SetActions } from './PatternPanel';
import { EMPTY_PICKS, firstPageResults, initialEditState, picksFromSet, slotViews } from '@/lib/rhyme/pattern';
import type { SlotEditState } from '@/lib/rhyme/pattern';
import { pcand, phit, pline, pmatch, pslot } from '@/lib/rhyme/pattern/fixtures';
import type { PatternSet } from '@/types/rhymePattern';

const noop = () => undefined;
const anoop = async () => undefined;

function pset(picks: Array<[string, string, string]>, score = 0.9123, over: Partial<PatternSet> = {}): PatternSet {
  return {
    picks: picks.map(([slotId, id, text]) => ({ slot_id: slotId, candidate: pcand(id, text, score) })),
    score,
    weakest: score,
    mean: score,
    fits: picks.length,
    band: 'strong',
    similarity: null,
    ...over,
  };
}

const edit: SlotEditState = {
  lines: [{ line: 0, wordCount: 5 }, { line: 1, wordCount: 5 }],
  slots: [
    { id: 's0', on: true, members: [{ line: 0, start: 0, end: 1 }, { line: 1, start: 0, end: 1 }] },
    { id: 's1', on: true, members: [{ line: 0, start: 4, end: 5 }, { line: 1, start: 4, end: 5 }] },
  ],
  nextUserId: 0,
};
const views = slotViews(edit, new Map());
const setA = pset([['s0', 'dict:a', 'steady'], ['s1', 'dict:c', 'strong']]);
const setB = pset([['s0', 'dict:b', 'heady'], ['s1', 'dict:d', 'long']], 0.8, { band: 'near', similarity: 0.42 });

function renderList(over: Partial<Parameters<typeof SetsList>[0]> = {}) {
  return renderToStaticMarkup(
    <SetsList sets={[setA, setB]} slots={views} picks={EMPTY_PICKS} loading={false} onApply={noop} onAddToBank={noop} {...over} />,
  );
}

describe('setScoreLabel', () => {
  it('shows two decimals', () => {
    expect(setScoreLabel(0.9123)).toBe('0.91');
  });
});

describe('SetsList', () => {
  it('is a details element, open by default, with the count', () => {
    const html = renderList();
    expect(html).toMatch(/^<details open=""/);
    expect(html).toContain('Sets (2)');
  });

  it('shows each set picks in slot order with a band dot and score', () => {
    const html = renderList();
    expect(html.indexOf('>steady<')).toBeLessThan(html.indexOf('>strong<'));
    expect(html.indexOf('>heady<')).toBeLessThan(html.indexOf('>long<'));
    expect(html.indexOf('>steady<')).toBeLessThan(html.indexOf('>heady<'));
    expect(html).toContain('data-band="strong"');
    expect(html).toContain('data-band="near"');
    expect(html).toContain('0.91');
    expect(html).toContain('0.80');
    expect((html.match(/data-set=/g) ?? []).length).toBe(2);
    expect(html).toContain('≈42%');
  });

  it('marks the set that is in the tray', () => {
    const html = renderList({ picks: picksFromSet(setB, new Set(['s0', 's1'])) });
    expect(html).toContain('data-set="1" aria-pressed="true"');
    expect(html).toContain('data-set="0" aria-pressed="false"');
  });

  it('has a "+ bank" button per row', () => {
    expect((renderList().match(/>\+ bank</g) ?? []).length).toBe(2);
  });

  it('explains an empty list, and a loading one', () => {
    expect(renderList({ sets: [] })).toContain('No sets: every slot needs at least one candidate.');
    expect(renderList({ sets: [], loading: true })).toContain('Searching…');
  });

  it('highlights spelling prefixes in picks', () => {
    const s = pset([['s0', 'dict:a', 'steadfast']]);
    const withPrefix: PatternSet = { ...s, picks: [{ slot_id: 's0', candidate: pcand('dict:a', 'steadfast', 0.9, { prefix_letters: 5 }) }] };
    expect(renderList({ sets: [withPrefix] })).toContain('>stead</mark>fast');
  });
});

describe('PatternPanelView with sets', () => {
  const session = { canvasId: 'c1', snippetId: 'sn', lineStart: 0, lineEnd: 2 };
  const lines = [pline(0, 'steady when the pressure on'), pline(1, 'already heavy weather wrong')];
  const slots = [pslot('s0', [[0, 0, 1], [1, 0, 1]]), pslot('s1', [[0, 4, 5], [1, 3, 4]])];
  const actions: PanelActions = {
    edit: noop, togglePick: noop, dismiss: noop, loadMoreSlot: anoop, loadMoreLines: anoop, makeSnippet: anoop,
    addPicksToBank: anoop, clearPicks: noop, materializeLine: anoop, exit: noop, reset: noop,
  };
  const setActions: SetActions = { applySet: noop, addSetToBank: anoop };

  function render(match: 'rhyme' | 'prefix') {
    const results = firstPageResults(
      {
        slots: slots.map((slot) => ({ slot, candidates: [pcand(`dict:${slot.id}`, `word ${slot.id}`, 0.9)], total: 1 })),
        line_matches: match === 'rhyme' ? [pmatch('note:n:0:0', 'ready and strong', [phit('s0', 0, 1, 'ready')])] : [],
        line_match_total: match === 'rhyme' ? 1 : 0,
        elapsed_ms: 1,
        sets: [setA],
        ...(match === 'prefix' ? { match: 'prefix' as const } : {}),
      },
      new Set(),
    );
    return renderToStaticMarkup(
      <PatternPanelView
        view={{ kind: 'ready', session, lines, edit: initialEditState(lines, slots), detected: new Map(slots.map((s) => [s.id, s])), results, picks: EMPTY_PICKS }}
        suggest={{ kind: 'done' }}
        paging={new Set()}
        notice={null}
        actionError={null}
        snippetLabel="steady"
        ignored={0}
        actions={actions}
        setActions={setActions}
      />,
    );
  }

  it('puts the sets list above the slot columns, with the match switch', () => {
    const html = render('rhyme');
    expect(html).toContain('Sets (1)');
    expect(html.indexOf('Sets (1)')).toBeLessThan(html.indexOf('data-column="A"'));
    expect(html).toContain('aria-label="Match"');
    expect(html).toContain('Whole-line');
  });

  it('hides the whole-line matches in prefix mode', () => {
    const html = render('prefix');
    expect(html).toContain('Sets (1)');
    expect(html).not.toContain('Whole-line');
  });

  it('without set actions (older callers) shows no sets list', () => {
    const results = firstPageResults({ slots: [], line_matches: [], line_match_total: 0, elapsed_ms: 1, sets: [setA] }, new Set());
    const html = renderToStaticMarkup(
      <PatternPanelView
        view={{ kind: 'ready', session, lines, edit: initialEditState(lines, slots), detected: new Map(), results, picks: EMPTY_PICKS }}
        suggest={{ kind: 'done' }}
        paging={new Set()}
        notice={null}
        actionError={null}
        snippetLabel="steady"
        ignored={0}
        actions={actions}
      />,
    );
    expect(html).not.toContain('Sets (');
  });
});
