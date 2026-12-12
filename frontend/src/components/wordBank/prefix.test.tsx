import { describe, it, expect } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import RhymesWithView from './RhymesWithView';
import { rhymeTabLabel } from './RhymesTab';
import { bw } from '@/lib/wordBank/fixtures';
import type { MatchSetting } from '@/lib/rhyme/match';

const noop = () => undefined;
const base = {
  text: '',
  minScore: 0.5,
  selected: new Set<string>(),
  onText: noop,
  onMinScore: noop,
  onToggleWord: noop,
  onSelectAll: noop,
  selectedWordText: 'confidence',
  selectedCount: 1,
};
const sound: MatchSetting = { match: 'prefix', prefixMode: 'sound' };
const spelling: MatchSetting = { match: 'prefix', prefixMode: 'spelling' };
const anchor = { text: 'confidence', rhyme_key: ['AH0', 'N', 'S'], syllable_count: 3 };

describe('word bank Rhymes tab: Rhyme | Prefix', () => {
  it('the tab and the view are titled "Rhymes with" in rhyme mode', () => {
    expect(rhymeTabLabel({ match: 'rhyme', prefixMode: 'spelling' })).toBe('Rhymes with');
    const html = renderToStaticMarkup(<RhymesWithView {...base} state={{ kind: 'idle' }} />);
    expect(html).toContain('aria-label="Rhymes with"');
    expect(html).toContain('placeholder="Rhymes with &quot;confidence&quot; (or type)"');
  });

  it('the tab and the view are titled "Shares a prefix with" in prefix mode', () => {
    expect(rhymeTabLabel(sound)).toBe('Shares a prefix with');
    const html = renderToStaticMarkup(<RhymesWithView {...base} match={sound} state={{ kind: 'idle' }} />);
    expect(html).toContain('aria-label="Shares a prefix with"');
    expect(html).toContain('placeholder="Shares a prefix with &quot;confidence&quot; (or type)"');
  });

  it('has the same Rhyme | Prefix switch as the sidebar', () => {
    const html = renderToStaticMarkup(<RhymesWithView {...base} state={{ kind: 'idle' }} />);
    expect(html).toContain('aria-label="Match"');
    expect(html).toContain('aria-label="Prefix by"');
  });

  it('highlights spelling prefixes on matches and names the list', () => {
    const html = renderToStaticMarkup(
      <RhymesWithView
        {...base}
        match={spelling}
        state={{ kind: 'ready', value: { anchor, matches: [{ word: bw('b', 'confidant'), score: 0.78, match_depth: 0, prefix_letters: 7 }], match: 'prefix', prefix_mode: 'spelling' } }}
      />,
    );
    expect(html).toContain('>confida</mark>nt');
    expect(html).toContain('aria-label="Prefix matches"');
  });

  it('a rhyme list has no highlight', () => {
    const html = renderToStaticMarkup(
      <RhymesWithView {...base} state={{ kind: 'ready', value: { anchor, matches: [{ word: bw('b', 'patience'), score: 0.9, match_depth: 2 }] } }} />,
    );
    expect(html).not.toContain('<mark');
    expect(html).toContain('aria-label="Rhyme matches"');
  });
});
