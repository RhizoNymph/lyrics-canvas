import type { PatternSet } from '@/types/rhymePattern';
import type { SlotView, TuplePicks } from '@/lib/rhyme/pattern';
import { isTraySet } from '@/lib/rhyme/pattern';
import { BAND_LABELS } from '@/lib/rhyme/order';
import { BAND_DOT_COLORS, slotColor } from '../rhymeColors';
import { btnStyle, monoStyle, mutedStyle } from '../sidebarStyles';
import { SimilarityBadge } from '../order/orderParts';
import PrefixText from '../match/PrefixText';

/** The set score as shown on its row. */
export function setScoreLabel(score: number): string {
  return score.toFixed(2);
}

interface Props {
  /** Server-ranked, best first. */
  sets: readonly PatternSet[];
  /** The on slots, in slot order (for each pick's colour). */
  slots: readonly SlotView[];
  /** The tray: the row holding exactly these picks shows as chosen. */
  picks: TuplePicks;
  loading: boolean;
  /** Tap a row: put the whole set in the tuple tray, replacing it. */
  onApply: (set: PatternSet) => void;
  onAddToBank: (set: PatternSet) => void;
}

/**
 * "Sets": ranked word sets for the next line(s), one pick per slot in slot order, each with its band dot
 * (band of the weakest pick) and score. Open by default; sits above the slot columns.
 */
export default function SetsList({ sets, slots, picks, loading, onApply, onAddToBank }: Props) {
  const indexOf = new Map(slots.map((s) => [s.id, s.index]));
  return (
    <details open style={{ border: '1px solid #2a2a4a', borderRadius: 4 }}>
      <summary style={{ cursor: 'pointer', fontSize: 12, fontWeight: 'bold', padding: '4px 6px', color: '#c0c0d8' }}>Sets ({sets.length})</summary>
      {sets.length === 0 ? (
        <div style={{ ...mutedStyle, padding: '4px 6px' }}>{loading ? 'Searching…' : 'No sets: every slot needs at least one candidate.'}</div>
      ) : (
        <div style={{ maxHeight: 180, overflowY: 'auto' }}>
          {sets.map((set, i) => {
            const chosen = isTraySet(set, picks);
            return (
              <div key={set.picks.map((p) => p.candidate.id).join('|')} style={{ display: 'flex', alignItems: 'center', gap: 4, borderTop: '1px solid #22223f', background: chosen ? '#2a2a4a' : 'transparent' }}>
                <button
                  type="button"
                  data-set={i}
                  aria-pressed={chosen}
                  onClick={() => onApply(set)}
                  title="Put this set in the tuple tray"
                  style={{ flex: 1, minWidth: 0, display: 'flex', alignItems: 'center', gap: 6, background: 'none', border: 'none', color: '#e0e0e0', cursor: 'pointer', padding: '4px 6px', textAlign: 'left' }}
                >
                  <span
                    data-band={set.band}
                    title={`${BAND_LABELS[set.band]} (weakest pick ${set.weakest.toFixed(2)}, ${set.fits} of ${set.picks.length} fit)`}
                    style={{ width: 8, height: 8, borderRadius: '50%', background: BAND_DOT_COLORS[set.band], flexShrink: 0 }}
                  />
                  <span style={{ flex: 1, minWidth: 0, fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {set.picks.map((p, j) => (
                      <span key={p.slot_id}>
                        {j > 0 && <span style={mutedStyle}> · </span>}
                        <span style={{ color: slotColor(indexOf.get(p.slot_id) ?? j), fontWeight: 'bold' }}>
                          <PrefixText text={p.candidate.text} letters={p.candidate.prefix_letters} />
                        </span>
                      </span>
                    ))}
                  </span>
                  <SimilarityBadge similarity={set.similarity} />
                  <span style={{ ...monoStyle, fontSize: 10, color: '#c0c0d8' }}>{setScoreLabel(set.score)}</span>
                </button>
                <button type="button" onClick={() => onAddToBank(set)} title="Add these words to the word bank" style={{ ...btnStyle, padding: '0 5px', fontSize: 10, marginRight: 4 }}>
                  + bank
                </button>
              </div>
            );
          })}
        </div>
      )}
    </details>
  );
}
