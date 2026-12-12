/**
 * TypeScript mirrors of the rhyme-suggest API contract.
 * See docs/features/rhyme_view.md ("API contract"). Keep field names identical to the
 * pydantic models in backend/app/schemas/rhyme.py.
 */
import type { GridLine } from './index';
import type { TagExprError } from '@/lib/tagExpr/errors';
import type { RhymeBand, RhymeOrder } from '@/lib/rhyme/order';

export type Stress = 0 | 1 | 2;
export type RhymeK = 1 | 2 | 3 | 4;
export type Provenance = 'note' | 'dictionary' | 'datamuse' | 'generated';
export type SourceName = 'notes' | 'dictionary';

export const RHYME_K_VALUES: readonly RhymeK[] = [1, 2, 3, 4];
export const STRESS_PATTERN = /^[012]+$/;
export const RHYME_PAGE_SIZE = 40;
export const RHYME_MAX_LIMIT = 100;

// ---- Match options (docs/features/rhyme_map.md#match-options) ----

/** Rhyme (tails) or prefix (fronts). */
export type MatchKind = 'rhyme' | 'prefix';
/** Prefix by sound (first syllables) or by spelling (leading letters). */
export type PrefixMode = 'sound' | 'spelling';

export const MATCH_KINDS: readonly MatchKind[] = ['rhyme', 'prefix'];
export const PREFIX_MODES: readonly PrefixMode[] = ['sound', 'spelling'];
export const DEFAULT_MATCH: MatchKind = 'rhyme';
export const DEFAULT_PREFIX_MODE: PrefixMode = 'sound';
export const MIN_PREFIX_LETTERS = 2;
export const MAX_PREFIX_LETTERS = 8;
export const DEFAULT_PREFIX_LETTERS = 3;

/**
 * Flat match fields shared by rhyme-suggest, pattern suggest, word bank rhymes and rhyme-map requests.
 * Each may be omitted for the server default (`rhyme`, `sound`, 3). `prefix_mode` is ignored for rhyme;
 * `min_prefix_letters` (2..8) only applies to spelling.
 */
export interface MatchOptions {
  match?: MatchKind;
  prefix_mode?: PrefixMode;
  min_prefix_letters?: number;
}

/**
 * Match options as applied, echoed at the top level of a response. The server leaves defaults off the
 * wire: absent `match` = "rhyme", absent `prefix_mode` = "sound".
 */
export interface MatchEcho {
  match?: MatchKind;
  prefix_mode?: PrefixMode;
}

export interface RhymeSyllable {
  onset: string[];
  nucleus: string;
  coda: string[];
  stress: Stress;
}

export interface RhymeUnit {
  id: string;
  text: string;
  provenance: Provenance;
  ephemeral: boolean;
  syllable_count: number;
  stress: string;
  rhyme_key: string[];
  syllables: RhymeSyllable[];
  /** Renders with the existing beat-grid cell code. */
  grid_line: GridLine;
  snippet_id?: string;
  line_index?: number;
  /** Note units: first word of the line included. Echoes `word_start` for a range anchor. */
  word_offset?: number;
  /** Range anchors only: one past the last word included. Null / absent for whole-line and suffix units. */
  word_end?: number | null;
  tags: string[];
}

export interface SyllableAlignment {
  cand_index: number | null;
  anchor_index: number | null;
  nucleus: number;
  coda: number;
  onset: number;
  total: number;
}

export interface RhymeCandidate extends RhymeUnit {
  score: number;
  match_depth: number;
  best_anchor_id: string;
  fits_slot: boolean;
  /** Right-to-left: index 0 is the final syllable. */
  alignment: SyllableAlignment[];
  source: SourceName;
  /**
   * Fixed rhyme-score band (lib/rhyme/order.ts). The server always sends it; optional here only so wire
   * fixtures written before the field existed still type-check (`rowBand` derives it from `score` then).
   */
  band?: RhymeBand;
  /** Cosine similarity to the anchor (4 decimals) when meaning order was applied; null otherwise. */
  similarity?: number | null;
  /**
   * Rhythm fit 0..1 (agreement of the candidate's stress with the slot's strong positions on the anchor
   * snippet's staff) when rhythm fit was applied; null otherwise. Optional like `band`.
   */
  rhythm_fit?: number | null;
  /** Shared leading letters; set only for match "prefix" with prefix_mode "spelling", null otherwise. */
  prefix_letters?: number | null;
}

/** Why a requested rhythm fit was not applied: the anchor snippet has no score, or a slot syllable is unplaced. */
export type RhythmUnavailableReason = 'no_score' | 'slot_unplaced';

/**
 * A snippet line (`line_index: null` = last non-empty line), optionally narrowed to the words
 * `[word_start, word_end)` of it. Ranges snap to word boundaries: the engine rhymes on words.
 */
export interface SnippetAnchorRef {
  kind: 'snippet';
  snippet_id: string;
  line_index: number | null;
  word_start?: number;
  /** Exclusive; omitted = to the end of the line. */
  word_end?: number;
}

export interface TextAnchorRef {
  kind: 'text';
  text: string;
}

export type AnchorRef = SnippetAnchorRef | TextAnchorRef;

/** The part of a selected snippet a rhyme query anchors on; `wordEnd` is exclusive. */
export interface AnchorRange {
  lineIndex: number;
  wordStart: number;
  wordEnd: number;
}

export interface Slot {
  syllable_count: number;
  /** Matches STRESS_PATTERN; a "0" marks a rest or unstressed beat. */
  stress: string;
}

export interface ScoreWeights {
  vowel: number;
  coda: number;
  onset: number;
}

export type DialectRuleKind = 'merge' | 'final_merge' | 'optional_final';

export interface DialectRule {
  kind: DialectRuleKind;
  source: string[];
  target: string[];
}

export interface DialectMap {
  rules: DialectRule[];
}

export interface DerivedFrom {
  provenance: Provenance;
  source_unit_id: string;
  score: number;
  match_depth: number;
  k: number;
  anchor_unit_id: string;
  anchor_text: string;
}

export interface RhymeSuggestRequest extends MatchOptions {
  canvas_id: string;
  anchors: AnchorRef[];
  context: AnchorRef[];
  slot: Slot | null;
  k: RhymeK;
  min_score: number;
  sources: SourceName[];
  include_rare: boolean;
  exclude_ids: string[];
  limit: number;
  offset: number;
  weights: ScoreWeights | null;
  dialect: DialectMap | null;
  /**
   * Normalized tag expression restricting the notes source to matching snippets. Omitted when the
   * sidebar's filter is empty; never sent when it does not parse.
   */
  tag_filter?: string;
  /** "meaning" = rhyme bands, then similarity to the anchors. Omitted for the server default "rhyme". */
  order?: 'meaning';
  /**
   * Rank by fit to the anchor snippet's score rhythm (contract §6). Sent only as `true`, only with a
   * snippet anchor; omitted = the server default false.
   */
  rhythm_fit?: true;
}

export interface RhymeSuggestResponse extends MatchEcho {
  anchors: RhymeUnit[];
  candidates: RhymeCandidate[];
  total: number;
  elapsed_ms: number;
  /** The order the server used; "rhyme" when meaning was asked but the model is unavailable. */
  order_applied?: RhymeOrder;
  /** True when rhythm fit was asked for and applied. Optional for wire fixtures written before it existed. */
  rhythm_applied?: boolean;
  /** Set when rhythm fit was asked for but not applied; null otherwise. */
  rhythm_unavailable_reason?: RhythmUnavailableReason | null;
}

// ---- Errors ----

export type RhymeErrorKind =
  | 'network'        // no response (offline, timeout, CORS)
  | 'not_found'      // 404: canvas not owned / missing
  | 'invalid_request' // 422: bad k, stress string, empty anchors
  | 'invalid_tag_filter' // the tag filter does not parse: blocked locally, or 422 invalid_tag_expression
  | 'server'         // 5xx or any other HTTP failure
  | 'unknown';       // non-HTTP failure

export type RhymeOperation = 'query' | 'materialize';

/** Typed failure for rhyme-view API calls. Stored in rhymeStore.error; never thrown to callers. */
export class RhymeError extends Error {
  readonly kind: RhymeErrorKind;
  readonly operation: RhymeOperation;
  readonly status: number | null;
  /** Where the tag filter fails to parse; set only for `invalid_tag_filter`. */
  readonly expressionError: TagExprError | null;

  constructor(
    kind: RhymeErrorKind,
    operation: RhymeOperation,
    message: string,
    status: number | null = null,
    expressionError: TagExprError | null = null,
  ) {
    super(message);
    this.name = 'RhymeError';
    this.kind = kind;
    this.operation = operation;
    this.status = status;
    this.expressionError = expressionError;
  }
}
