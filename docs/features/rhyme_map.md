# Rhyme Map, Prefix Matching and Ranked Sets

Status: **in progress**. The spec branch (`feat/rhyme-map-spec`) has the contract, the front scorer,
the shared prefix vectors, the schemas and the TS / Kotlin wire types. Endpoints and UI come from seven
phase-2 branches (see [Branches](#branches)). `feat/prefix-match-backend` adds the prefix indexes and
prefix mode on rhyme-suggest, pattern suggest columns and word bank rhymes
([Prefix indexes and prefix suggestions](#prefix-indexes-and-prefix-suggestions)).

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

Candidates gain `prefix_letters: int | None` (shared leading letters; set only in spelling mode, omitted from the JSON otherwise, like the echoes)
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

Built on `feat/prefix-match-backend`. Prefix mode never touches the rhyme engine: `match="rhyme"`
requests take exactly the code paths they took before (the only shared change is a `prefix_letters`
tiebreak that is 0 for every rhyme candidate).

### Query types (`backend/app/services/phonetics/prefix.py`)

```python
@dataclass(frozen=True, slots=True)
class SoundPrefix:            # front scorer
    min_score: float
    k: int | None = None      # None: each anchor's min(4, syllables)
@dataclass(frozen=True, slots=True)
class SpellingPrefix:         # shared leading letters; min_score is not used
    min_letters: int
PrefixQuery = SoundPrefix | SpellingPrefix

@dataclass(frozen=True, slots=True)
class PrefixIndexes:          # a FrontIndex and a SpellingIndex over the same units
    front: FrontIndex; spelling: SpellingIndex
    @classmethod
    def build(cls, units, dialect) -> PrefixIndexes

@dataclass(frozen=True, slots=True)
class PrefixMatch:            # scores[i] = score against anchor i; prefix_letters = fewest shared (spelling)
    unit: Unit; scores: tuple[RhymeScore, ...]; prefix_letters: int | None
    weakest: int              # property: index of the lowest score (first on ties)

def common_front(indexes, anchors, query, exclude=frozenset(), limit=5000) -> list[PrefixMatch]  # every anchor
def anchor_front(indexes, anchor, query, limit, exclude) -> dict[str, tuple[RhymeScore, int | None]]  # one anchor
def prefix_rank_key(score, prefix_letters) -> tuple[int, float, int]  # shared letters, score, depth
def front_k(anchor: Unit, query: SoundPrefix) -> int
```

`common_front` (pattern slots) queries each anchor (5000 hits each), keeps the units every anchor
returned (like `slot_candidates`), and drops the anchors themselves, `exclude` ids and units whose text equals an
anchor's text ignoring case. A spelling hit is a `RhymeScore(score=spelling_score, match_depth=0,
alignment=())`.

`backend/app/services/match_options.py` turns a request's `MatchOptions` into a query:
`prefix_query(req, *, min_score, k) -> PrefixQuery | None` (None for rhyme) and
`applied_prefix_mode(req)` (the echo: the request's mode in prefix mode, `"sound"` otherwise).

### FrontIndex (`backend/app/services/phonetics/front_index.py`)

```python
class FrontIndex:
    def __init__(self, dialect: DialectMap, weights: FrontWeights = DEFAULT_FRONT_WEIGHTS)
    def insert(self, unit: Unit) -> None        # RhymeIndexError: other dialect / no syllables
    def remove(self, unit_id: str) -> None
    def query(self, pron, k, min_score, limit, exclude=frozenset(), weights=None) -> list[IndexHit]
    def get(self, unit_id) -> Unit | None; __len__; __contains__
```

Buckets: first effective syllable nucleus -> first onset -> unit ids. A query applies the index dialect
to `pron`, walks `vowel_neighbours(first nucleus)` (kept only when `nucleus_similarity >= 0.8`) and,
inside each, the onsets with `onset_similarity == 1.0` (the gate). Each member is scored with
`front_score(anchor, member, k)`; members sharing their first `k` syllables share the score, so each
distinct front is scored once per query. Hits need `score > 0` and `>= min_score`; sorted by score
desc, match_depth desc, unit id. `RhymeQueryError` for `k` outside 1..4, `limit < 1`, `min_score`
outside [0, 1]. Tests check it equals brute-force `front_score` over a word list (k 1..4, several
`min_score`) and over the whole dictionary.

### SpellingIndex (`backend/app/services/phonetics/spelling_index.py`)

```python
@dataclass(frozen=True, slots=True)
class SpellingHit:
    unit_id: str; shared: int; score: float
class SpellingIndex:
    def __init__(self, units: Iterable[Unit])   # sorted (spelling_letters(text), id); read-only after
    def query(self, text, min_prefix_letters, limit, exclude=frozenset()) -> list[SpellingHit]
```

`bisect_left` on the anchor's first `min_prefix_letters` letters, scan while entries start with them,
keep `spelling_match(anchor, letters, min)` (so identical letter strings, "can't" / "cant", never
match), score `shared / min(len)`. Sorted by shared desc, score desc, id (see
[Spelling order and meaning order](#spelling-order-and-meaning-order)). An anchor with fewer letters
than the minimum has no hits. Units are spelled from their whole text (a multi-word unit's letters run
across its words).

### Where the indexes live

- **Dictionary**: `sources/dictionary.py` keeps one `DictionaryIndexes(rhyme, prefix)` per
  `(dialect digest, include_rare)` in the existing 4-entry LRU (`build_dictionary_indexes` builds the
  rhyme index, then `PrefixIndexes.build(rhyme.units())`, logged as
  `phonetics.dictionary.prefix_built units=... elapsed_ms=...`). `DictionarySource.index()` still returns
  the rhyme index; `indexes()` and `prefix_indexes()` are new. Every caller reaches it from a worker
  thread (`asyncio.to_thread`), never the event loop.
- **Notes**: `NotesSource` builds its `RhymeIndex` and its `PrefixIndexes` lazily on first use, so a
  rhyme request never builds prefix indexes and a prefix request never builds a rhyme index.
- **Pattern note spans**: `rank_prefix_slots` builds `PrefixIndexes` over the `NoteSpans` units (the
  same detection spans as rhyme mode) once per request, in the worker thread.

`CandidateSource` gains `suggest_prefix(anchors, query, limit, exclude)`;
`sources.base.suggest_prefix_from_indexes` mirrors `suggest_from_index`: it queries each anchor
(`anchor_front`) and keeps, per unit, the **best** anchor by `prefix_rank_key` (shared letters, score,
match depth; the first anchor on ties) as the candidate's score, `prefix_letters` and `best_anchor_id`.
Anchors, `exclude` ids and texts equal to an anchor's are dropped; ranked by shared letters, score,
match depth, id.

### `/api/nlp/rhyme-suggest` with `match="prefix"`

`rhyme_suggest_service.suggest`:

1. `query = prefix_query(req, min_score=req.min_score, k=req.k)`.
2. Anchors resolve as in rhyme mode. Rhythm fit is never planned (`rhythm_applied` false,
   `rhythm_unavailable_reason` null) even when `rhythm_fit` is true.
3. Notes: the tag-filtered records become **one-word units** (`note_word_units`:
   `note:<snippet>:<line>:<i>-<i+1>`, `word_end` set, grid slice of that word), skipping the anchor
   lines. A front belongs to a word, not to a line suffix.
4. Each source runs `suggest_prefix` in the worker thread: as in rhyme mode, a candidate shares a
   front with **at least one** anchor and is scored by the best one (`best_anchor_id`).
5. The rest is the rhyme pipeline: drop texts equal to an anchor's, one candidate per note line
   (`dedupe_note_suffixes`), `rank` (`prefix_letters`, score, match depth, notes first, context tags,
   id), `order` (rhyme or meaning bands), paging, `total`.
6. Candidates carry `prefix_letters` (spelling); the response echoes `match` / `prefix_mode`.

### `/api/nlp/rhyme-pattern/suggest` with `match="prefix"`

`rhyme_pattern_service.suggest` sets `SuggestParams.prefix` and `SlotRequest.front_k` (the request
slot's `k`, None when not given), turns line matches off (`line_matches` false, so notes are only loaded
when `"notes"` is a source; `line_matches == []`, `line_match_total == 0`) and asks
`default_dictionary_prefix(dialect, include_rare)` for the dictionary prefix indexes.
`rank_slots` hands prefix requests to `rank_prefix_slots`: per slot, `common_front` over the slot members
with `SoundPrefix(min_score, k=front_k)` (None: each member's own front length, `min(4, syllables)`) or
the spelling query, as `SlotCandidate(unit, scores, prefix_letters)`. `rank_slot(..., front=True)`
drops units whose text is or **starts with** a member's text (`repeats_member_front`), keeps one span
per note line and ranks by shared letters (spelling), then as in rhyme mode. Members are still all
required and the weakest member scores. Ordering, offsets, paging and `member_scores` are unchanged.
Slots whose members share no front get an empty column.

### `/api/word-bank/rhymes` with `match="prefix"`

`word_bank/rhymes.rank_prefix(anchor_text, anchor_unit, words, query, limit, exclude_id, exclude_text)`
scores every bank word (a bank is small; no index): sound = `front_score(anchor, word, k)` with
`k = req.k` (needs both pronunciations; `min_score` applies, score > 0), spelling = `spelling_match` /
`spelling_score` (letters only, so an anchor or word without a pronunciation can still match). Same
exclusions as rhyme mode (the anchor word id, or an equal typed text). Sorted by shared letters, score,
match depth, lower(text), id; `order="meaning"` and `limit` as in rhyme mode. Matches carry
`prefix_letters`; the response echoes `match` / `prefix_mode`.

### Spelling order and meaning order

Spelling results rank by **shared letters first** (most first), then `spelling_score`, then the usual
tiebreaks (rhyme-suggest: match depth, notes first, context tags, id; pattern: mean member score,
match depth, notes first, id; word bank: lower(text), id). `score` and `band` still come from
`spelling_score` (shared / shorter word), so in rhyme order a row's band can be better than the band of
the row above it: for "confidently", confident (9 letters, 1.0, perfect) and confidential (9, 0.75,
near) come before confidence (8, 0.8, near), and "con" (3 letters, 1.0, perfect) comes last. Sound
prefix candidates have no shared letters (0), so they keep score-first order.

`order="meaning"` is unchanged and reads the bands: the first `MEANING_POOL` (1500) rows of the
shared-letters order are grouped by band of `spelling_score` (perfect first), then by similarity. So in
meaning order a short word that is all prefix ("con", "cone" for "confidence") sits in the perfect band
above long shared prefixes in the strong / near bands; within a band, meaning decides. This is
intended: meaning order is "band, then meaning" for every mode, and the pool still favours the longest
shared prefixes. Tests check that spelling meaning rows are band-sorted.

### Measured (warm dictionary index, 27k common words, laptop, 2026-12-12)

`tests/phonetics/test_prefix_dictionary.py` logs `prefix.timing` and checks a 200 ms budget:

| query | hits | best of 3 |
|---|---|---|
| sound "confidence" k=2 / k=3 | 537 / 421 | 4.1 / 5.8 ms |
| sound "cat" k=1, "station" k=2 | 349 / 51 | 1.1 / 0.5 ms |
| sound "other" k=2 (empty onset, big bucket) | 1194 | 10.5 ms |
| sound "letter" k=4 | 334 | 3.3 ms |
| spelling "confidence" 2 / 3 letters | 1134 / 447 | 3.1 / 1.2 ms |
| spelling "re" 2 letters | 928 | 2.0 ms |

Samples for "confidence" (dictionary, limit 15): sound k=2 -> conference, conferences, confident,
confidential, confidentiality, confidently, confirmation, confiscated (1.0), convent, conversation, ...
(0.959); spelling 3 letters (shared letters) -> confident, confidential, confidentiality, confidently
(8), confirm, confined, confines, confirms, configure, confirmed, configuration, configurations,
configured, confinement, confirmation (5).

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

Prefix backend (`feat/prefix-match-backend`):

| File | Role / key exports |
|---|---|
| `backend/app/services/phonetics/front_index.py` | `FrontIndex` (first-syllable buckets, `query` -> `IndexHit`) |
| `backend/app/services/phonetics/spelling_index.py` | `SpellingIndex`, `SpellingHit` |
| `backend/app/services/phonetics/prefix.py` | `SoundPrefix`, `SpellingPrefix`, `PrefixQuery`, `PrefixIndexes`, `PrefixMatch`, `common_front`, `front_k`, `base_pronunciation` |
| `backend/app/services/match_options.py` | `prefix_query`, `applied_prefix_mode` (request options -> query / echo) |
| `backend/app/services/phonetics/index.py` | `RhymeIndex.units()` (feeds the prefix build) |
| `backend/app/services/phonetics/sources/base.py` | `Candidate.prefix_letters`, `CandidateSource.suggest_prefix`, `suggest_prefix_from_indexes` |
| `backend/app/services/phonetics/sources/dictionary.py` | `DictionaryIndexes`, `build_dictionary_indexes`, `DictionarySource.indexes()` / `prefix_indexes()` / `suggest_prefix` |
| `backend/app/services/phonetics/sources/notes.py` | lazy `index` / `prefix_indexes`, `suggest_prefix` |
| `backend/app/services/rhyme_suggest_service.py` | prefix branch in `suggest`, `note_word_units`, `prefix_letters` on candidates, `rank` tiebreak |
| `backend/app/services/rhyme_pattern/suggest.py` | `SlotRequest.front_k`, `SuggestParams.prefix`, `rank_prefix_slots`, `repeats_member_front`, `rank_slot(front=)` |
| `backend/app/services/phonetics/pattern/candidates.py` | `SlotCandidate.prefix_letters` |
| `backend/app/services/rhyme_pattern/models.py` | `prefix_letters` into `PatternCandidateModel` |
| `backend/app/services/rhyme_pattern_service.py` | `default_dictionary_prefix`, prefix query, line matches off in prefix mode, echoes |
| `backend/app/services/word_bank/rhymes.py`, `backend/app/api/word_bank.py` | `rank_prefix`, `RhymeMatch.prefix_letters`; `/rhymes` prefix branch and echoes |
| `backend/tests/phonetics/test_front_index.py`, `test_spelling_index.py`, `test_prefix_query.py`, `test_prefix_dictionary.py` | brute-force index checks, multi-anchor semantics, dictionary cache / brute force / timing |
| `backend/tests/prefix/` | route tests for the three endpoints in both prefix modes (shared fake client in `conftest.py`) |
| `backend/tests/word_bank/test_prefix_rhymes.py` | `rank_prefix` unit tests |

Still planned: `backend/app/services/phonetics/map/`, `backend/app/services/rhyme_map_service.py`,
endpoint in `backend/app/api/nlp.py`, `backend/app/services/rhyme_pattern/sets.py`; web API client, map
store, overlay, sidebar switch, sets list; Android repository, map view-model, overlay, sheet switch,
sets list.

## Invariants

- `front_score` is symmetric, in [0, 1], 0 when the gate fails, exactly 1.0 for identical leading
  syllables over the full padded depth; `k` outside 1..4 raises `RhymeQueryError`.
- `score.py` behaviour is unchanged; `front.py` only reuses its helpers.
- `spec/prefix_vectors.json` is generated, never hand-edited; the backend test fails on drift.
- `prefix_mode` never changes rhyme results; `min_prefix_letters` never changes sound results.
- In prefix mode, `line_matches` is empty and `line_match_total` 0; `rhythm_fit` is not applied.
- The anchor itself and candidates whose text equals the anchor's (case-insensitive) are never
  suggested in prefix mode; spelling never returns identical letter strings.
- `FrontIndex.query` equals brute-force `front_score` filtered by `score > 0` and `>= min_score`;
  `SpellingIndex.query` equals brute-force `spelling_match` (tests over word lists and the dictionary).
- The dictionary prefix indexes share the rhyme index's cache key and entry, and are built off the
  event loop; a rhyme request never builds prefix indexes (notes) and vice versa.
- Rhyme-suggest prefix candidates share a front with at least one anchor, scored by (and pointing at)
  the best one; pattern prefix candidates share a front with every slot member, scored by the weakest,
  and their spelling `prefix_letters` is the fewest letters shared with any member.
- Spelling results are ordered by shared letters first in rhyme order; `score` / `band` are always
  `spelling_score` / `band_of(spelling_score)`.
- Map: every grid cell belongs to at most one group; every group has >= 2 members and a band of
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

## Decisions made on the prefix backend branch

- **Any anchor, best score** in rhyme-suggest prefix mode, mirroring rhyme mode ("at least one anchor,
  best score", `best_anchor_id` = that anchor). Coordinator decision after review; the contract's first
  text said "every anchor, weakest" and was corrected. Pattern slots keep every member and the weakest.
- **Notes are single words in rhyme-suggest prefix mode** (`note_word_units`), not line suffixes: a
  suffix candidate would show the rest of the line. One word per note line is kept, as rhyme mode keeps
  one suffix per line. Pattern prefix columns use the same detection spans as rhyme columns (1..2
  words), dropping spans that start with a member's text.
- **Spelling ignores `min_score`** everywhere (min_prefix_letters is its threshold), as the map does.
- **Spelling ranks by shared letters first** (coordinator decision after review): ranking by
  `spelling_score` put "con" / "cone" / "cong" above "confident" for "confidence", backwards for lyric
  ideas. Score and band values are unchanged; meaning order still bands by them (see
  [Spelling order and meaning order](#spelling-order-and-meaning-order)).
- **Request `weights` do not apply to prefix mode**: they are rhyme weights (vowel, coda, onset with a
  low onset weight); the front scorer always uses `DEFAULT_FRONT_WEIGHTS`. The dialect map applies.
- **Pattern front depth** without a slot `k`: each member's own `min(4, syllables)`.
- **Word bank** scores the bank directly (no index) and lets spelling work for words without a
  pronunciation.
