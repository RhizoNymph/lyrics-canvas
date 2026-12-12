# Rhyme Map, Prefix Matching and Ranked Sets

Status: **in progress**. The spec branch (`feat/rhyme-map-spec`) has the contract, the front scorer,
the shared prefix vectors, the schemas and the TS / Kotlin wire types. Endpoints and UI come from seven
phase-2 branches (see [Branches](#branches)).

The user's request: "inside a snippet page, highlight a number of lines and be able to see the syllables
across them that rhyme as well as new sets of words that rhyme with them to give ideas for the next
line(s). Also, I want to be able to find words with shared prefixes too. They might not technically be
rhymes but they often make for good lyrics."

Three features share one contract:

1. **Rhyme map**: select 1..16 lines in the snippet editor. The syllables that rhyme with each other
   across (and inside) those lines are coloured by group (`POST /api/nlp/rhyme-map`).
2. **Prefix matching**: `match = "prefix"` on rhyme-suggest, pattern suggest, word bank rhymes and the
   rhyme map finds words that share a *front* (by sound or by spelling) instead of a tail.
3. **Ranked sets**: pattern suggest also returns ranked word sets (one pick per slot) for the next line.

Built on the [Rhyme View](./rhyme_view.md) engine and [Rhyme Patterns](./rhyme_patterns.md).
Clients: web ([web_rhyme_patterns.md](./web_rhyme_patterns.md), [web_word_bank.md](./web_word_bank.md))
and Android ([android_rhyme_patterns.md](./android_rhyme_patterns.md),
[android_word_bank.md](./android_word_bank.md)); their phase-2 docs extend those.

User decisions: web **and** Android editors. Prefix works by sound **and** by spelling (toggle). Prefix
shows up across the selected lines (map), as suggestions, and in the word bank. "Next line" ideas are
ranked word sets. Defaults the user accepted: a partial line selection counts as the whole line; the map
works on a single line (internal rhymes); a sound prefix needs at least the first syllable's onset and
vowel to match.

No DB migration. Server and APK ship together. Merge order: spec, then backends, then clients.

## Scope

- Shared match options (`match`, `prefix_mode`, `min_prefix_letters`) on four requests, echoed on
  responses; `prefix_letters` on candidates.
- The front (sound prefix) scorer and the spelling prefix helpers; shared vectors
  `spec/prefix_vectors.json`.
- Prefix indexes (`FrontIndex`, `SpellingIndex`) and prefix mode in rhyme-suggest, pattern suggest
  columns and word bank rhymes.
- `POST /api/nlp/rhyme-map` (groups of rhyming / prefix-sharing syllable cells over 1..16 lines).
- Ranked sets in pattern suggest.
- Web and Android: editor "Rhymes in these lines" action and map overlay, Rhyme | Prefix switch, sets
  list, word bank prefix view.

## Non-scope

- Persisting maps, groups or sets; every request recomputes them.
- Maps across several snippets or non-consecutive lines.
- Prefix matching in pattern **detect** (detect is unchanged), whole-line matches in prefix mode, and
  rhythm fit in prefix mode.
- Word bank families in prefix mode (families are unchanged).
- Changing rhyme scores: `score.py` behaviour is untouched.

## Match options

```python
MatchKind = Literal["rhyme", "prefix"]          # app/schemas/rhyme.py
PrefixMode = Literal["sound", "spelling"]
```

Flat fields, same names on every request (`MatchOptions` mixin in `app/schemas/rhyme.py`):

| field | type | default | notes |
|---|---|---|---|
| `match` | MatchKind | `"rhyme"` | |
| `prefix_mode` | PrefixMode | `"sound"` | ignored when `match == "rhyme"` |
| `min_prefix_letters` | int 2..8 | `3` | spelling mode only |

Requests: `RhymeSuggestRequest` (POST /api/nlp/rhyme-suggest), `PatternSuggestRequest`
(POST /api/nlp/rhyme-pattern/suggest), `BankRhymesRequest` (POST /api/word-bank/rhymes) and
`RhymeMapRequest`.

Responses echo `match` and `prefix_mode` (as applied) at the top level (`MatchEcho` mixin) on
`RhymeSuggestResponse`, `PatternSuggestResponse` and `BankRhymesResponse`. **Wire rule:** a default
echo is left off the wire (`Field(exclude_if=...)`): absent `match` means `"rhyme"`, absent
`prefix_mode` means `"sound"`. So rhyme responses keep their earlier shape, and the TS and Kotlin types
default the fields. `RhymeMapResponse` always carries both (required fields).

Candidates gain `prefix_letters: int | None = None` (shared leading letters; set only in spelling mode)
on `RhymeCandidateModel` (and so `RhymeSuggestCandidateModel` and `PatternCandidateModel`) and on
`BankRhymeMatch`. In prefix mode `score`, `band` and `match_depth` keep their meaning but come from the
front scorer: `match_depth` = leading syllables (sound) that score >= 0.8; spelling sets
`match_depth = 0`.

Clients send the request fields only when they differ from the default (web: optional properties;
Android: nullable fields omitted, `requestValue` helpers, like `order`). The new `RhymeMapRequest`
sends all of them on Android (non-null defaults).

## Front scorer

`backend/app/services/phonetics/front.py` (spec branch).

```python
@dataclass(frozen=True, slots=True)
class FrontWeights:              # onset=1.0, vowel=1.0, coda=0.5; RhymeQueryError when any is < 0
    onset: float; vowel: float; coda: float   # or onset + vowel <= 0
DEFAULT_FRONT_WEIGHTS = FrontWeights()
FRONT_GATE_NUCLEUS = 0.8

def front_score(a: Pronunciation, b: Pronunciation, k: int, weights=DEFAULT_FRONT_WEIGHTS) -> RhymeScore
def coda_similarity_left(a: Syllable, b: Syllable) -> float
def spelling_letters(text: str) -> str
def spelling_prefix(a: str, b: str) -> int
def spelling_score(a: str, b: str) -> float
def spelling_match(a: str, b: str, min_prefix_letters: int) -> bool
```

`front_score` mirrors `score.score`, aligned **left to right**:

1. `k` must be in 1..4 (`RhymeQueryError`). `d = min(k, len a, len b)`; `d == 0` gives `ZERO_SCORE`.
2. **Gate**: the first syllables need `onset_similarity == 1.0` (identical onsets; two empty onsets
   match) and `nucleus_similarity >= 0.8`, else `ZERO_SCORE`.
3. Syllable `i` (0 = first) of `a` pairs with syllable `i` of `b`, for `i < d`. Per pair: onset
   (`onset_similarity`, left-aligned), nucleus (`nucleus_similarity`), coda (`coda_similarity_left`:
   phones paired from the start; dialect-deletable final phones may still drop at `DELETABLE_COST`).
4. Pair total = `(onset*ons + vowel*nuc + coda*cod) / (onset + vowel + coda)`. The **deepest** aligned
   syllable (`i = d - 1`) leaves out its coda (mirror of the rhyme rule leaving out the deepest onset):
   `(onset*ons + vowel*nuc) / (onset + vowel)`. A pair with every counted part at 1.0 totals exactly 1.0.
5. Score = depth-weighted mean (`DEPTH_WEIGHTS = (1.0, 0.7, 0.5, 0.35)`, depth 0 = first syllable) over
   `padded = min(k, max(len a, len b))` syllables; missing syllables of the shorter side score 0.
   When `d == padded` and every total is 1.0 the score is exactly 1.0.
6. `match_depth` = number of leading pairs with total >= 0.8. Alignment entries have
   `a_index = b_index = i`.

The scorer does not exclude identical pronunciations; callers exclude the anchor word itself and
candidates whose text equals the anchor's (case-insensitive). Default `k` for prefix requests is the
request's `k` (rhyme-suggest default 2); pattern slots use the slot's `k` if given, else
`min(4, member syllables)`.

Spelling: `spelling_letters` lowercases and keeps only letters (`str.isalpha`, so any Unicode letter);
apostrophes, hyphens, spaces and digits drop. `spelling_prefix` is the common leading run of the two
letter strings; `spelling_score = shared / min(len_a, len_b)` (0 when either is empty). A spelling match
needs `shared >= min_prefix_letters` **and** different letter strings (`spelling_match`).

### Vectors

`spec/prefix_vectors.json`, generated by `backend/scripts/gen_prefix_vectors.py` from the reference with
real CMU pronunciations under the default dialect map (`DEFAULT_DIALECT_MAP.apply(pronounce(word))`):

```json
{"version": 1,
 "sound":    [{"a", "b", "k", "score", "match_depth"}],
 "spelling": [{"a", "b", "shared", "score"}]}
```

Scores are rounded to 4 decimals. `backend/tests/phonetics/test_prefix_vectors.py` fails when the file
drifts from the reference. Hand-checked anchors:

| pair | k | score | why |
|---|---|---|---|
| confidants / confidence | 2 | 1.0 | K AA N . F AH agree |
| confidants / confidence | 3 | 0.9489 | third syllable D AE (N T S) vs D AH (N S): same onset, near vowel, coda ignored |
| capital / capitol | 3 | 0.9618 | K AE . P AH/IH . T AH L |
| butter / button | 2 | 1.0 | the deepest coda (R / N) is ignored |
| con / confidence | 2 / 3 | 0.5882 / 0.4545 | short vs long: padding |
| other / utter | 1 | 1.0 | empty onsets match |
| construct / conscious | 1, 2 | 0 | gate: CMU reduces con- in construct to K **AH** N, conscious is K **AA** N (similarity 0.37) |
| bat / cat | 1, 2 | 0 | gate: onset |
| bat / bit | 1, 2 | 0 | gate: vowel (AE / IH 0.67) |

## Prefix indexes and prefix suggestions

Prefix backend branch (internal).

- `FrontIndex` (`phonetics/front_index.py`): buckets on the first syllable `(onset, nucleus)`, fuzzy on
  the nucleus via `vowel_neighbours` (the onset must be exact per the gate). `query(pron, k, min_score,
  limit, exclude)` scores bucket members with `front_score`. Built beside `RhymeIndex` in the dictionary
  registry (same cache key: dialect, include_rare) and in `NotesSource`.
- `SpellingIndex` (`phonetics/spelling_index.py`): sorted `(letters, unit_id)` list; `bisect` on the
  anchor's first `min_prefix_letters` letters, then `spelling_score`.
- Multi-word units (spans, phrases): sound uses the unit's pronunciation from its first syllable;
  spelling uses `spelling_letters` of the whole unit text.
- `/api/nlp/rhyme-suggest` with `match="prefix"`: candidates share a front with every anchor
  (weakest-anchor score, as rhyme does). Sources, tag filter, `order`, paging and `slot` / `fits_slot`
  behave the same. `rhythm_fit` is ignored in prefix mode (`rhythm_applied` false).
- `/api/nlp/rhyme-pattern/suggest` with `match="prefix"`: each slot column lists candidates sharing a
  front with every slot member; `line_matches` is empty and `line_match_total` 0. Detect is unchanged.
- `/api/word-bank/rhymes` with `match="prefix"`: bank words sharing a front with the anchor; the UI
  calls this view "Shares a prefix with". Families are unchanged.

## Rhyme map

`POST /api/nlp/rhyme-map`; models in `backend/app/schemas/rhyme_map.py`. Bearer auth; the canvas must be
the caller's, the snippet the caller's and placed on that canvas.

```python
MAX_MAP_LINES = 16; MAX_MAP_GROUPS = 24; MAP_MIN_SCORE = 0.75
MapBand = Literal["perfect", "strong", "near"]        # loose groups are never returned

class RhymeMapRequest(MatchOptions):
    canvas_id: str (min 1); snippet_id: str (min 1)
    line_start: int >= 0; line_end: int >= 0           # exclusive; 1..16 lines (service -> map_range_invalid)
    min_score: float 0.3..1.0 = 0.75                    # rhyme and sound prefix; spelling uses min_prefix_letters
    weights: ScoreWeightsModel | None; dialect: DialectMapModel | None

class MapSyllableRef(BaseModel):
    cell_index: int >= 0        # index into that line's grid_line.cells (rest cells count)
    word_index: int >= 0        # words only (rests excluded), as PatternWordModel.word_index
    syllable_index: int >= 0    # within the word

class MapMemberModel(SpanRef):               # line_index, word_start, word_end
    text: str
    syllables: list[MapSyllableRef]          # >= 1; the cells to colour, left to right
    prefix_letters: int | None = None        # spelling mode

class MapGroupModel(BaseModel):
    id: str                     # "g0", "g1", ... in response order
    colour: int 0..23           # = position in response order
    label: str                  # rhyme: medoid rhyme key joined by "-"; sound: first syllables; spelling: shared letters
    members: list[MapMemberModel]   # >= 2; reading order (line, then word_start)
    cohesion: float             # mean pairwise score
    band: MapBand               # band_of(cohesion)
    syllable_count: int >= 1    # syllables coloured per member (max over members)
    lines_covered: int >= 1     # distinct line_index among members

class RhymeMapResponse(BaseModel):
    lines: list[PatternLineModel]   # same model as pattern detect
    groups: list[MapGroupModel]     # <= 24
    match: MatchKind; prefix_mode: PrefixMode   # required here
    elapsed_ms: float
```

Errors: `map_range_invalid` (422, `detail = RhymeMapErrorBody{error, message}`) when the range has 0 or
more than 16 lines, or no line with words; canvas / snippet not found use the existing 404 shapes. Log
line `rhyme_map ... groups=%d members=%d elapsed_ms=%.1f`.

### Algorithm (map backend branch, `backend/app/services/phonetics/map/`)

Rhyme mode:

1. Candidate spans: every word span of 1..`MAX_SPAN_WORDS` words from the `line_spans` rules (function
   words never alone, except a stressed line-final one), on **every** line at every position.
2. Score every non-overlapping pair of spans (same line allowed) with `PairScorer` / `score` at
   `k = min(4, stressed tail of either)`; keep pairs `>= min_score`. Never pair two spans whose last word
   is the same word (case-insensitive).
3. Cluster with average-linkage agglomeration (the `word_bank/families.py` approach) at `min_score`.
4. Resolve overlaps: each grid syllable cell belongs to at most one group. Process groups by
   (members * syllable_count desc, cohesion desc); a later group drops members whose cells are taken and
   is discarded below 2 members. Prefer the longer (multi-syllable) reading over a 1-syllable one
   covering the same cells.
5. Coloured cells per member: the aligned tail syllables (first aligned syllable to the end of the
   span), mapped to `cell_index` via the grid line (`word_index` on cells, rests skipped).
6. Order groups: lines_covered desc, members desc, cohesion desc, first member position; cap 24.

Sound-prefix mode: the same steps with **single words** (and 2-word spans starting on a content word),
`front_score` at `k = min(4, len)`, colouring the leading aligned syllables that score >= 0.8 (at least
the first). Same-word repeats are excluded the same way (by first word).

Spelling mode: single content words; group words sharing >= `min_prefix_letters` leading letters (the
longest common prefix shared by >= 2 words, greedy longest first); colour every cell of the word that
holds any of the first `prefix_letters` letters (by syllable text lengths in the grid cells; fall back to
the first cell).

### Map backend (feat/rhyme-map-backend)

Data and control flow:

```
POST /api/nlp/rhyme-map (api/nlp.py: rhyme_map)
  └─ rhyme_map_service.rhyme_map(req, user_id, DbPatternRepository)
       1. _load: canvas owned -> snippet owned and placed on it (else 404 CanvasNotFound / SnippetNotFound)
       2. mode_of(req) -> RhymeMode(min_score, weights) | SoundMode(min_score) | SpellingMode(min_prefix_letters)
       3. resolve_map_range: 1..16 lines inside the snippet, >= 1 with words (else MapRangeInvalidError -> 422)
          lines load like rhyme patterns (rhyme_pattern/resolve.pattern_line: stored phonetics, tokens, grid)
       4. line_model(line) per line (the PatternLineModel sent back) -> map_line(): MapLine over its grid cells
       5. asyncio.to_thread(build_map(lines, mode, snippet_id, dialect))       phonetics/map (pure)
            rhyme / sound:  candidates -> PairGraph -> average_linkage -> fit_group -> resolve_overlaps
            spelling:       spelling_candidates -> spelling_groups
            -> order_groups (cap 24)
       6. group_model(i, g): id "g<i>", colour i; members -> MapSyllableRef(cell_index, word_index, syllable_index)
       7. log "rhyme_map snippet=.. lines=.. word_lines=.. match=.. prefix_mode=.. min_score=.. min_prefix_letters=..
               groups=.. members=.. elapsed_ms=.."
```

Engine steps (`backend/app/services/phonetics/map/`):

1. **Candidates** (`candidates.py`), ids = reading order. Rhyme: every `line_spans` span of every line
   (key = last word). Sound: single content words and 2-word spans starting on a content word (key =
   first word). Spelling: single content words. A 2-word span points at its key word's 1-word candidate
   (`shorter`). Keys are lowercased, punctuation stripped (`word_key`).
2. **Pair graph** (`pairs.py`). Pairs that overlap on a line or share a key **conflict** (never in one
   group). Rhyme edges: `PairScorer.pair` at `min(k_a, k_b)` (the stressed tails, <= 4; same vowel
   skeleton prefilter as detect and suggest), depth = that `k`. Sound edges: candidates bucketed by first
   onset (the gate needs it equal), `front_score` at `k = min(4, max(len a, len b))`, depth =
   `max(1, match_depth)`. Edges below `min_score` are dropped, then **dominated** edges: a 2-word reading
   whose 1-word reading matches the same partner as well and as deep adds nothing ("it's sloppy" /
   "copy"), and a reading whose longer reading matches the partner **deeper** gives way to it ("be" /
   "copy" at 1 syllable loses to "top be" / "copy" at 2).
3. **Clusters** (`cluster.py`): average linkage over the edge scores (0 where no edge) of the candidates
   that have an edge, merging while the best average is >= `min_score`; conflicts are cannot-links that
   propagate through merges; ties take the lowest `(row, column)`.
4. **Groups** (`resolve.fit_group`): each member colours `depth` syllables, the deepest match it has in
   its group: rhyme = the last `depth` syllables of the span (`cells.tail_cells`, right-aligned onto the
   word's grid cells), sound = the first `depth` (`cells.lead_cells`, left-aligned). Members whose words
   have no grid cell drop. Cohesion = mean unthresholded pairwise score (4 dp); a group needs >= 2
   members, cohesion >= `min_score` and a non-loose band. Label from the medoid (highest mean score):
   rhyme = `tail_key` at its depth joined by "-", sound = its coloured leading phones (the deepest
   syllable without coda) joined by "-".
5. **Overlaps** (`resolve.resolve_overlaps`): groups by `(members * syllable_count desc, cohesion desc,
   first member)`; a later group loses members with a taken cell, is refitted (step 4 on the survivors)
   or dropped below 2 members.
6. **Spelling** (`spelling.py`): greedy, longest prefix first: for `L` from the longest word down to
   `min_prefix_letters`, ungrouped words bucket by their first `L` letters; a bucket with >= 2 different
   words is a group (label = the `L` letters, `prefix_letters = L`); a repeated word joins once and its
   repeats are used up. Cells: every cell holding one of the first `L` letters, by the letters of each
   cell's syllable text (`cells.spelling_cells`; first cell when cells carry no letters).
7. **Order** (`order.py`): lines covered desc, members desc, cohesion desc, first member; at most 24.

Map backend decisions (contract gaps filled here):

- **Longer reading wins on depth.** Beside dropping a 2-word reading that adds nothing, a shorter
  reading's edge gives way to a longer reading's deeper edge with the same partner, so the user's
  "copy / sloppy / top be" colours "top be" (2 syllables) rather than "be" (1).
- **Sound `k`** is `min(4, max(len a, len b))` (padding like `score`), so "con" / "confidence" does not
  pass (0.45) while equal-length fronts score fully. Sound mode uses the default `FrontWeights`;
  `weights` on the request applies to rhyme mode only.
- **Coloured depth per member** is the deepest match with any other member of its group (rhyme: `k`;
  sound: `match_depth`, at least 1).
- **Spelling band** is `band_of(mean spelling_score)` raised to at least "near": meeting
  `min_prefix_letters` is the spelling threshold, and `MapBand` has no loose.
- **`syllable_index`** is the cell's position among its word's grid cells. When the stored pronunciation
  and the grid disagree on a word's syllable count, tails map right-aligned and fronts left-aligned,
  clamped, without repeating a cell.
- **Echo**: `prefix_mode` echoes the request value even in rhyme mode (it is ignored there).
- **Range**: blank lines are not lines (as everywhere in the grid); a rest-only line counts toward the
  1..16 but not as a line with words. `line_end` past the snippet is `map_range_invalid`.

## Ranked sets

Added to `/api/nlp/rhyme-pattern/suggest`. Request: `sets: bool = True`, `set_limit: int 1..50 = 20`.
Response: `sets: list[PatternSetModel]` (empty when `sets` is false or a slot has no candidates; an
empty list is left off the wire, clients default it to `[]`).

```python
class SetPickModel(BaseModel):
    slot_id: str
    candidate: PatternCandidateModel

class PatternSetModel(BaseModel):
    picks: list[SetPickModel]   # one per request slot, slot order
    score: float                # 4 dp
    weakest: float              # min pick score
    mean: float                 # mean pick score
    fits: int >= 0              # picks with fits_slot
    band: Band                  # band_of(weakest)
    similarity: float | None    # mean pick similarity in meaning order, else None
```

- Beam search over each slot's top 12 ranked candidates (the full ranked list, before paging and
  offsets, after `order`), beam width 200, slot by slot.
- A set never repeats a word: pick texts are distinct case-insensitively, and no pick's last word
  equals another's last word.
- `score = (0.6 * weakest + 0.4 * mean) * (0.85 + 0.15 * fits / len(picks))`.
- `order="rhyme"`: score desc, weakest desc, then pick ids. `order="meaning"`: band of weakest (perfect
  first), then mean similarity desc, then score desc.
- Works in prefix mode too (picks come from the prefix columns).

## Clients

Wire types (spec branch): TS in `frontend/src/types/` and Kotlin in
`android/core/model/src/main/kotlin/dev/nymph/lyrics/model/`.

### Editor entry (web `InlineGridEditor.tsx`; Android editor)

- A text selection touching 1+ lines shows **"Rhymes in these lines"** in the selection menu (beside
  "Add to word bank", `components/wordBank/EditorBankMenu.tsx`). Web shortcut Ctrl/Cmd+Shift+M with an
  Alt+Shift+M fallback (check it is free). The selection extends to whole lines.
- It turns on the **map overlay** for those lines: coloured backgrounds / underlines on member syllable
  cells (24 distinct colours, theme-aware, readable in light and dark; index = `group.colour`), and a
  compact control strip: Rhyme | Prefix, Sound | Spelling (prefix only), strength (near 0.75 / strong
  0.85 / perfect 0.95 -> `min_score`), group chips (label, member count, band). Tapping a chip highlights
  that group and lists its members.
- With 2+ lines it also opens the rhyme sidebar (web) / sheet (Android) in **Pattern mode** on the same
  range (existing detect), so the sets list is right there.
- Group action **"Use as slot"** (groups covering >= 2 lines): a slot from the last member on each line,
  added through the existing pattern slot reducer (its order rules apply; show its error if rejected).
  Disabled for 1-line groups.
- The overlay closes on Esc / close / a text edit; while open, edits re-run it debounced (600 ms).
  Overlay state lives in its own store / view-model, not in the snippet.

### Prefix and sets UI

- Rhyme sidebar / sheet: a **Rhyme | Prefix** switch (Sound | Spelling sub-toggle) driving `match` /
  `prefix_mode` for single-anchor suggestions and pattern columns. Spelling highlights the first
  `prefix_letters` letters of each candidate.
- Pattern mode: a **Sets** list above the slot columns (default open): each row shows the picks in slot
  order with a band dot and score; tap = put the whole set in the tuple tray (replacing it); "+ bank"
  adds its words to the word bank. Sets reload with the columns.
- Word bank: the Rhymes tab gets the same switch; prefix title "Shares a prefix with".

## Data flow

```
editor selection (lines a..b) ──► POST /api/nlp/rhyme-map ──► rhyme_map_service
      │                                 (canvas/snippet checks, range -> map_range_invalid)
      │                                 └─► phonetics/map: spans -> pair scores (score | front_score | spelling)
      │                                      -> clusters -> overlap resolution -> cells -> ordered groups
      │◄── RhymeMapResponse {lines, groups[members[syllables[cell_index]]]} ── overlay colours cells
      │
      └─(2+ lines)─► pattern detect (unchanged) ─► slots ─► pattern suggest {match, prefix_mode, sets}
                                                            ├─ rhyme: RhymeIndex / notes   ─┐
                                                            ├─ prefix: FrontIndex / SpellingIndex
                                                            └─ sets: beam over top-12 per column ─► sets list / tuple tray

rhyme sidebar / word bank switch ─► rhyme-suggest / word-bank rhymes {match, prefix_mode, min_prefix_letters}
                                    └─ response echoes match / prefix_mode (absent = default), prefix_letters per row
```

## Files

Spec branch:

| File | Role / key exports |
|---|---|
| `backend/app/services/phonetics/front.py` | `front_score`, `FrontWeights`, `DEFAULT_FRONT_WEIGHTS`, `FRONT_GATE_NUCLEUS`, `coda_similarity_left`, `spelling_letters`, `spelling_prefix`, `spelling_score`, `spelling_match` (reuses `score.py` helpers: `_paired_cost`, `onset_similarity`, `nucleus_similarity`, `DEPTH_WEIGHTS`, `ZERO_SCORE`) |
| `backend/scripts/gen_prefix_vectors.py` | writes `spec/prefix_vectors.json` (`python -m scripts.gen_prefix_vectors` from backend/) |
| `spec/prefix_vectors.json` | shared sound / spelling prefix vectors v1 |
| `backend/app/schemas/rhyme.py` | `MatchKind`, `PrefixMode`, `MIN/MAX/DEFAULT_PREFIX_LETTERS`, `MatchOptions`, `MatchEcho`; `prefix_letters` on `RhymeCandidateModel`; `RhymeSuggestRequest(MatchOptions)`, `RhymeSuggestResponse(MatchEcho)` |
| `backend/app/schemas/rhyme_pattern.py` | `PatternSuggestRequest(PatternLines, MatchOptions)` + `sets` / `set_limit` (`DEFAULT_SET_LIMIT`, `MAX_SET_LIMIT`); `SetPickModel`, `PatternSetModel`; `PatternSuggestResponse(MatchEcho)` + `sets` |
| `backend/app/schemas/word_bank.py` | `BankRhymesRequest(MatchOptions)`, `BankRhymeMatch.prefix_letters`, `BankRhymesResponse(MatchEcho)` |
| `backend/app/schemas/rhyme_map.py` | `MAX_MAP_LINES`, `MAX_MAP_GROUPS`, `MAP_MIN_SCORE`, `MapBand`, `RhymeMapRequest`, `MapSyllableRef`, `MapMemberModel`, `MapGroupModel`, `RhymeMapResponse`, `RhymeMapErrorBody`, `RhymeMapErrorResponse` |
| `backend/tests/phonetics/test_front.py`, `test_prefix_vectors.py`, `backend/tests/test_rhyme_map_schemas.py` | scorer edge cases, vectors, schema validation |
| `docs/api/openapi.json` | regenerated snapshot (new request / response fields) |
| `frontend/src/types/rhyme.ts` | `MatchKind`, `PrefixMode`, `MATCH_KINDS`, `PREFIX_MODES`, defaults, `MatchOptions`, `MatchEcho`; `RhymeCandidate.prefix_letters` |
| `frontend/src/types/rhymePattern.ts` | `sets` / `set_limit`, `SetPick`, `PatternSet`, `PATTERN_SET_LIMIT`, `PATTERN_MAX_SET_LIMIT`; match options and echo |
| `frontend/src/types/wordBank.ts` | match options on `BankRhymesBody`, `BankRhymeMatch.prefix_letters`, echo on `BankRhymesResponse` |
| `frontend/src/types/rhymeMap.ts` | `RhymeMapRequest`, `MapSyllableRef`, `MapMember`, `MapGroup`, `MapBand`, `RhymeMapResponse`, `RhymeMapErrorBody`, `isRhymeMapErrorBody`, `MAP_*` constants |
| `frontend/src/types/rhymeMap.test.ts` | type and constant tests |
| `android/core/model/.../Rhyme.kt` | `MatchKind`, `PrefixMode` (with `requestValue`), `PrefixLimits`; request fields (nullable, omitted), response echoes (defaulted), `RhymeCandidate.prefixLetters` |
| `android/core/model/.../RhymePattern.kt` | request `match` / `prefixMode` / `minPrefixLetters` / `sets` / `setLimit`; `SetPick`, `PatternSet`; response echo + `sets`; `PatternCandidate.prefixLetters`; `PatternLimits.SET_LIMIT` / `MAX_SET_LIMIT` |
| `android/core/model/.../WordBank.kt` | `BankRhymesRequest.of(..., match, prefixMode, minPrefixLetters)` (sends only fields that change the query), `BankRhymeMatch.prefixLetters`, response echo |
| `android/core/model/.../RhymeMap.kt` | `MapLimits`, `RhymeMapRequest`, `MapSyllableRef`, `MapMember`, `MapBand` (no loose; `rhymeBand`), `MapGroup`, `RhymeMapResponse`, `RhymeMapErrorCode` |
| `android/core/model/src/test/.../RhymeMapDtoTest.kt` | DTO encoding / decoding / round-trip tests |

Map backend (`feat/rhyme-map-backend`):

| File | Role / key exports |
|---|---|
| `backend/app/services/phonetics/map/__init__.py` | `build_map` and the engine types |
| `backend/app/services/phonetics/map/types.py` | `MapCell`, `MapLine`, `RhymeMode`, `SoundMode`, `SpellingMode`, `MapMode`, `CellRef`, `MapCandidate`, `MapMember`, `MapGroup` (frozen; `syllable_count`, `lines_covered`, `first`) |
| `backend/app/services/phonetics/map/candidates.py` | `rhyme_candidates`, `sound_candidates`, `spelling_candidates`, `word_key` |
| `backend/app/services/phonetics/map/pairs.py` | `PairEdge`, `PairGraph` (`edge`, `conflict`, `raw`, `pair`, `similarity`, `conflicts`), `rhyme_graph`, `sound_graph`, `conflicting` |
| `backend/app/services/phonetics/map/cluster.py` | `average_linkage(similarity, cannot, min_score)` |
| `backend/app/services/phonetics/map/resolve.py` | `fit_group`, `refit_with`, `resolve_overlaps` |
| `backend/app/services/phonetics/map/spelling.py` | `spelling_groups`, `spelling_band` |
| `backend/app/services/phonetics/map/cells.py` | `word_cells`, `tail_cells`, `lead_cells`, `spelling_cells` |
| `backend/app/services/phonetics/map/labels.py` | `rhyme_label`, `sound_label` |
| `backend/app/services/phonetics/map/order.py` | `order_groups` |
| `backend/app/services/phonetics/map/build.py` | `build_map(lines, mode, *, snippet_id, dialect)` |
| `backend/app/services/rhyme_map_service.py` | `rhyme_map`, `resolve_map_range`, `MapRange`, `mode_of`, `map_line`, `group_model`, `MapErrorCode`, `RhymeMapError`, `MapRangeInvalidError` |
| `backend/app/api/nlp.py` | `POST /api/nlp/rhyme-map` (`rhyme_map`), `map_http_error` |
| `backend/tests/rhyme_map/` | per-module unit tests, realistic fixtures (`test_build.py`), service and route tests |

Phase 2 (planned): `backend/app/services/phonetics/{front_index.py, spelling_index.py}`,
`backend/app/services/rhyme_pattern/sets.py`, prefix handling in `rhyme_suggest_service.py`,
`rhyme_pattern/suggest.py`, `rhyme_pattern_service.py`, `word_bank/rhymes`; web API client, map store,
overlay, sidebar switch, sets list; Android repository, map view-model, overlay, sheet switch, sets list.

## Invariants

- `front_score` is symmetric, in [0, 1], 0 when the gate fails, exactly 1.0 for identical leading
  syllables over the full padded depth; `k` outside 1..4 raises `RhymeQueryError`.
- `score.py` behaviour is unchanged; `front.py` only reuses its helpers.
- `spec/prefix_vectors.json` is generated, never hand-edited; the backend test fails on drift.
- `prefix_mode` never changes rhyme results; `min_prefix_letters` never changes sound results.
- In prefix mode, `line_matches` is empty and `line_match_total` 0; `rhythm_fit` is not applied.
- The anchor itself and candidates whose text equals the anchor's (case-insensitive) are never
  suggested in prefix mode.
- Map: the engine is pure and deterministic (same lines and mode, same groups); every grid cell belongs to at most one group; every group has >= 2 members and a band of
  perfect / strong / near; `colour` = response position < 24; members in reading order; two members
  never end in the same word (rhyme) or start with the same word (sound prefix).
- Sets: one pick per slot in slot order; no repeated text or last word within a set; `band` =
  `band_of(weakest)`.
- Wire: absent `match` = "rhyme", absent `prefix_mode` = "sound", absent `sets` = `[]`; clients send
  match fields only when they differ from the default (except Android's `RhymeMapRequest`).

## Contract decisions made on the spec branch

- **confidants / confidence**: CMU gives the third syllables different vowels (D AE N T S vs D AH N S),
  so they agree fully through k = 2 (1.0) and score 0.9489 at k = 3, not 1.0. The exact-1.0
  "deepest coda ignored" example is butter / button at k = 2.
- **construct / conscious** fails the gate (score 0): CMU reduces con- in construct to AH, conscious has
  AA, and AH / AA similarity is 0.37. Kept as a documented gate failure rather than loosening the gate
  (other reduced-vowel pairs like monster / monday, remember / remind and apple / applause fail too).
- **Default echoes off the wire**: the response echo fields and an empty `sets` are excluded when they
  hold their default, so existing response-shape tests and older clients see the same bodies. Clients
  default them.
- **`spelling_match`** added to `front.py` so every branch applies the same "shared >= min and letters
  differ" rule.
- **`MapBand`** is a narrower literal / enum (no `loose`) on all three sides.
- `FrontWeights` validation: non-negative, `onset + vowel > 0` (the parts the deepest syllable keeps).

## Branches

Spec (first): `feat/rhyme-map-spec`. Phase 2, all from the spec branch, in parallel:

1. `feat/rhyme-map-backend`: `phonetics/map/`, `services/rhyme_map_service.py`, endpoint in `api/nlp.py`.
2. `feat/prefix-match-backend`: front / spelling indexes, `match` handling in rhyme-suggest, pattern
   suggest columns, word bank rhymes.
3. `feat/pattern-sets-backend`: sets in pattern suggest (`services/rhyme_pattern/sets.py`).
4. `feat/web-editor-rhyme-map`: editor action, overlay, legend, use-as-slot, API client.
5. `feat/web-prefix-and-sets`: sidebar switch, sets list, word bank switch.
6. `feat/android-editor-rhyme-map`: same as 4 on Android.
7. `feat/android-prefix-and-sets`: same as 5 on Android.

Expected overlaps: 2 and 3 both touch `services/rhyme_pattern/suggest.py` and
`rhyme_pattern_service.py`; 4 and 5 the pattern store / panel; 6 and 7 the pattern view-model.
