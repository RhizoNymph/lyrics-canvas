import { useRhymeMatchStore } from '@/stores/rhymeMatchStore';
import { MATCH_LABELS, PREFIX_MODE_LABELS, isPrefix } from '@/lib/rhyme/match';
import type { MatchSetting } from '@/lib/rhyme/match';
import { MATCH_KINDS, PREFIX_MODES } from '@/types/rhyme';
import type { MatchKind, PrefixMode } from '@/types/rhyme';
import { btnStyle, labelStyle, primaryBtnStyle } from '../sidebarStyles';

const MATCH_TITLES: Readonly<Record<MatchKind, string>> = {
  rhyme: 'Words that rhyme (share an ending)',
  prefix: 'Words that share a beginning; not rhymes, but often good together',
};

const PREFIX_TITLES: Readonly<Record<PrefixMode, string>> = {
  sound: 'Same first sounds (at least the first syllable onset and vowel)',
  spelling: 'Same leading letters (at least 3)',
};

/** Fit rhythm is a rhyme-only ranking: the server ignores it in prefix mode, so the switch hides then. */
export function rhythmToggleShown(setting: MatchSetting): boolean {
  return !isPrefix(setting);
}

interface ViewProps {
  setting: MatchSetting;
  onMatch: (match: MatchKind) => void;
  onPrefixMode: (mode: PrefixMode) => void;
  /** Visible label above the switch; omitted = none (the groups keep their accessible names). */
  label?: string;
}

const segment = (on: boolean, disabled = false) => ({
  ...(on ? primaryBtnStyle : btnStyle),
  padding: '2px 8px',
  fontSize: 11,
  ...(disabled ? { opacity: 0.4, cursor: 'default' } : {}),
});

/**
 * "Rhyme | Prefix" segmented switch with the "Sound | Spelling" sub-toggle. The sub-toggle stays visible
 * (so the layout does not jump) but is disabled while the switch is on Rhyme.
 */
export function MatchSwitchView({ setting, onMatch, onPrefixMode, label }: ViewProps) {
  const prefix = isPrefix(setting);
  return (
    <div>
      {label !== undefined && <span style={labelStyle}>{label}</span>}
      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <div role="radiogroup" aria-label="Match" style={{ display: 'flex', gap: 2 }}>
          {MATCH_KINDS.map((m) => (
            <button key={m} type="button" role="radio" aria-checked={setting.match === m} onClick={() => onMatch(m)} title={MATCH_TITLES[m]} style={segment(setting.match === m)}>
              {MATCH_LABELS[m]}
            </button>
          ))}
        </div>
        <div role="radiogroup" aria-label="Prefix by" aria-disabled={!prefix} style={{ display: 'flex', gap: 2 }}>
          {PREFIX_MODES.map((m) => {
            const on = prefix && setting.prefixMode === m;
            return (
              <button
                key={m}
                type="button"
                role="radio"
                aria-checked={setting.prefixMode === m}
                disabled={!prefix}
                onClick={() => onPrefixMode(m)}
                title={prefix ? PREFIX_TITLES[m] : 'Switch to Prefix to choose sound or spelling'}
                style={segment(on, !prefix)}
              >
                {PREFIX_MODE_LABELS[m]}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/** The switch bound to the viewer's remembered setting (shared by the sidebar, pattern columns and word bank). */
export default function MatchSwitch({ label }: { label?: string }) {
  const setting = useRhymeMatchStore((s) => s.setting);
  const setMatch = useRhymeMatchStore((s) => s.setMatch);
  const setPrefixMode = useRhymeMatchStore((s) => s.setPrefixMode);
  return <MatchSwitchView setting={setting} onMatch={setMatch} onPrefixMode={setPrefixMode} label={label} />;
}
