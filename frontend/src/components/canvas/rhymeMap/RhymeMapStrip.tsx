import type { CSSProperties, ReactNode } from 'react';
import { useRhymeMapStore, mapResponseOf } from '@/stores/rhymeMapStore';
import type { OpenMapView } from '@/stores/rhymeMapStore';
import { useRhymePatternStore } from '@/stores/rhymePatternStore';
import { MAP_STRENGTHS, describeRhymeMapError, describeUseAsSlotProblem, membersByLine, useAsSlotCheck } from '@/lib/rhyme/map';
import type { MapOptions, MapStrength, UseAsSlotCheck } from '@/lib/rhyme/map';
import { BAND_LABELS } from '@/lib/rhyme/order';
import type { MatchKind, PrefixMode } from '@/types/rhyme';
import type { MapGroup } from '@/types/rhymeMap';
import { EDITOR_MAP_THEME, mapSwatch } from './mapPalette';

export interface MapStripActions {
  close: () => void;
  setMatch: (match: MatchKind) => void;
  setPrefixMode: (mode: PrefixMode) => void;
  setStrength: (strength: MapStrength) => void;
  focusGroup: (groupId: string) => void;
  useAsSlot: (groupId: string) => void;
}

export interface MapStripViewProps {
  view: OpenMapView;
  options: MapOptions;
  notice: string | null;
  scale: number;
  /** Whether "Use as slot" is available for a group (Pattern mode state). */
  slotCheck: (group: MapGroup) => UseAsSlotCheck;
  actions: MapStripActions;
}

const MATCH_LABELS: Record<MatchKind, string> = { rhyme: 'Rhyme', prefix: 'Prefix' };
const PREFIX_LABELS: Record<PrefixMode, string> = { sound: 'Sound', spelling: 'Spelling' };

function Segmented<T extends string>(props: { label: string; values: readonly T[]; labels: Record<T, string>; value: T; onChange: (v: T) => void; s: number }) {
  const { s } = props;
  return (
    <span role="group" aria-label={props.label} style={{ display: 'inline-flex', border: '1px solid #3a3a5c', borderRadius: 4, overflow: 'hidden' }}>
      {props.values.map((v) => {
        const on = v === props.value;
        return (
          <button
            key={v}
            type="button"
            aria-pressed={on}
            onClick={() => props.onChange(v)}
            style={{ background: on ? 'rgba(99, 102, 241, 0.35)' : 'transparent', color: on ? '#fff' : '#a0a0c0', border: 'none', padding: `${1 * s}px ${6 * s}px`, fontSize: 10 * s, cursor: 'pointer' }}
          >
            {props.labels[v]}
          </button>
        );
      })}
    </span>
  );
}

const STRENGTH_LABELS: Record<MapStrength, string> = { near: BAND_LABELS.near, strong: BAND_LABELS.strong, perfect: BAND_LABELS.perfect };

/** One-letter band marks on the chips. */
const BAND_MARKS: Record<MapGroup['band'], string> = { perfect: 'P', strong: 'S', near: 'N' };

function statusText(view: OpenMapView): string | null {
  const r = view.result;
  if (r.kind === 'loading') return 'Mapping…';
  if (r.kind === 'failed') return describeRhymeMapError(r.error);
  return null;
}

export function emptyMapMessage(options: MapOptions): string {
  if (options.match === 'prefix') return options.prefixMode === 'spelling' ? 'No words share leading letters here.' : 'No words share a first syllable here.';
  return options.strength === 'near' ? 'No rhymes in these lines.' : 'No rhymes at this strength; try a weaker one.';
}

/**
 * The map's legend and controls under the editor header: Rhyme | Prefix, Sound | Spelling (prefix only),
 * strength, close; then one chip per group (colour, label, member count, band). Tapping a chip highlights
 * that group and lists its members with "Use as slot".
 */
export function RhymeMapStripView({ view, options, notice, scale: s, slotCheck, actions }: MapStripViewProps) {
  const response = mapResponseOf(view.result);
  const status = statusText(view);
  const focused = response?.groups.find((g) => g.id === view.focusedGroupId) ?? null;
  const row: CSSProperties = { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 * s };
  const lineLabel = view.target.lineEnd - view.target.lineStart === 1 ? `line ${view.target.lineStart + 1}` : `lines ${view.target.lineStart + 1}–${view.target.lineEnd}`;

  let chips: ReactNode = null;
  if (response !== null) {
    chips =
      response.groups.length === 0 ? (
        <span style={{ color: '#8a8aaa', fontSize: 10 * s }}>{emptyMapMessage(options)}</span>
      ) : (
        response.groups.map((g) => {
          const swatch = mapSwatch(g.colour, EDITOR_MAP_THEME);
          const on = g.id === view.focusedGroupId;
          return (
            <button
              key={g.id}
              type="button"
              data-group-id={g.id}
              aria-pressed={on}
              onClick={() => actions.focusGroup(g.id)}
              title={`${g.members.length} members on ${g.lines_covered} line${g.lines_covered === 1 ? '' : 's'} · ${BAND_LABELS[g.band]} (${g.cohesion.toFixed(2)})`}
              style={{
                display: 'inline-flex', alignItems: 'center', gap: 4 * s, background: on ? swatch.fill : 'transparent', color: '#e0e0e0',
                border: `1px ${swatch.lineStyle} ${swatch.line}`, borderRadius: 10 * s, padding: `${1 * s}px ${6 * s}px`, fontSize: 10 * s, cursor: 'pointer',
                opacity: view.focusedGroupId === null || on ? 1 : 0.55,
              }}
            >
              <span aria-hidden style={{ width: 8 * s, height: 8 * s, borderRadius: '50%', background: swatch.line, flexShrink: 0 }} />
              <span style={{ fontFamily: 'monospace' }}>{g.label}</span>
              <span style={{ color: '#a0a0c0' }}>×{g.members.length}</span>
              <span style={{ color: '#a0a0c0' }} aria-label={BAND_LABELS[g.band]}>
                {BAND_MARKS[g.band]}
              </span>
            </button>
          );
        })
      );
  }

  let members: ReactNode = null;
  if (focused !== null) {
    const check = slotCheck(focused);
    members = (
      <div style={{ ...row, color: '#c0c0d8', fontSize: 10 * s }} data-focused-group={focused.id}>
        {membersByLine(focused).map(([line, ms]) => (
          <span key={line}>
            <span style={{ color: '#7a7a9a' }}>L{line + 1}</span> {ms.map((m) => m.text).join(' · ')}
          </span>
        ))}
        <span style={{ flex: 1 }} />
        <button
          type="button"
          disabled={!check.ok}
          title={check.ok ? 'Add the last member on each line as a pattern slot' : describeUseAsSlotProblem(check.reason)}
          onClick={() => actions.useAsSlot(focused.id)}
          style={{ background: 'rgba(0,0,0,0.3)', color: check.ok ? '#fff' : '#6a6a8a', border: '1px solid #3a3a5c', borderRadius: 4, padding: `${1 * s}px ${6 * s}px`, fontSize: 10 * s, cursor: check.ok ? 'pointer' : 'default' }}
        >
          Use as slot
        </button>
      </div>
    );
  }

  return (
    <div
      role="region"
      aria-label="Rhyme map"
      data-keep-editor-open
      style={{ display: 'flex', flexDirection: 'column', gap: 4 * s, padding: `${4 * s}px ${8 * s}px`, background: 'rgba(99, 102, 241, 0.08)', borderBottom: '1px solid #2a2a4a' }}
    >
      <div style={row}>
        <span style={{ fontSize: 10 * s, color: '#c7d2fe', fontWeight: 'bold' }}>Rhyme map · {lineLabel}</span>
        <Segmented label="Match" values={['rhyme', 'prefix'] as const} labels={MATCH_LABELS} value={options.match} onChange={actions.setMatch} s={s} />
        {options.match === 'prefix' && (
          <Segmented label="Prefix by" values={['sound', 'spelling'] as const} labels={PREFIX_LABELS} value={options.prefixMode} onChange={actions.setPrefixMode} s={s} />
        )}
        {!(options.match === 'prefix' && options.prefixMode === 'spelling') && (
          <Segmented label="Strength" values={MAP_STRENGTHS} labels={STRENGTH_LABELS} value={options.strength} onChange={actions.setStrength} s={s} />
        )}
        {status !== null && (
          <span role="status" style={{ fontSize: 10 * s, color: view.result.kind === 'failed' ? '#fca5a5' : '#8a8aaa' }}>
            {status}
          </span>
        )}
        <span style={{ flex: 1 }} />
        <button type="button" onClick={actions.close} title="Close the rhyme map (Esc)" aria-label="Close the rhyme map" style={{ background: 'none', border: 'none', color: '#a0a0c0', cursor: 'pointer', fontSize: 14 * s, lineHeight: 1 }}>
          ×
        </button>
      </div>
      {chips !== null && <div style={row}>{chips}</div>}
      {members}
      {notice !== null && <div style={{ fontSize: 10 * s, color: '#fcd34d' }}>{notice}</div>}
    </div>
  );
}

/** The strip wired to the map and pattern stores; renders nothing unless the map is open on `snippetId`. */
export default function RhymeMapStrip({ snippetId, scale }: { snippetId: string; scale: number }) {
  const view = useRhymeMapStore((st) => st.view);
  const options = useRhymeMapStore((st) => st.options);
  const notice = useRhymeMapStore((st) => st.notice);
  const patternView = useRhymePatternStore((st) => st.view);
  if (view.kind !== 'open' || view.target.snippetId !== snippetId) return null;
  const store = useRhymeMapStore.getState();
  return (
    <RhymeMapStripView
      view={view}
      options={options}
      notice={notice}
      scale={scale}
      slotCheck={(group) => useAsSlotCheck(group, patternView, view.target)}
      actions={{
        close: store.close,
        setMatch: store.setMatch,
        setPrefixMode: store.setPrefixMode,
        setStrength: store.setStrength,
        focusGroup: store.focusGroup,
        useAsSlot: (id) => void store.useAsSlot(id),
      }}
    />
  );
}
