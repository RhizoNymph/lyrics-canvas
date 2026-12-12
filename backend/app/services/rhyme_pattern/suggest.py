"""Per-slot candidates and whole-line matches for POST /api/nlp/rhyme-pattern/suggest.

In prefix mode (``SuggestParams.prefix``) each column lists units sharing a front with every slot
member (``phonetics.prefix.common_front``) and there are no line matches.

Pure given its inputs (records, indexes): ``app/services/rhyme_pattern_service.py`` loads the
data and runs ``compute`` in a worker thread.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.schemas.rhyme_pattern import LineMatchHit, LineMatchModel, PatternCandidateModel
from app.services.phonetics.dialect import DialectMap
from app.services.phonetics.index import RhymeIndex
from app.services.phonetics.pattern.candidates import SlotCandidate, slot_candidates
from app.services.phonetics.pattern.line_match import HitOption, best_hits
from app.services.phonetics.pattern.spans import MAX_SPAN_WORDS, line_spans
from app.services.phonetics.pattern.types import PatternSlot
from app.services.phonetics.prefix import PrefixIndexes, PrefixQuery, SoundPrefix, common_front
from app.services.phonetics.score import ScoreWeights
from app.services.phonetics.sources.base import SourceName
from app.services.phonetics_service import note_unit, split_lines
from app.services.rhyme_pattern.models import line_match_model, pattern_candidate_model
from app.services.rhyme_pattern.resolve import PatternLine, pattern_line
from app.services.rhyme_suggest_service import SnippetRecord, fits_slot, snippet_phonetics
from app.schemas.rhyme import Slot
from app.services.rhyme_order import Ordered, rhyme_order


@dataclass(frozen=True, slots=True)
class NoteSpans:
    """A RhymeIndex over the spans of the eligible note lines, and those lines."""

    index: RhymeIndex
    records: Mapping[str, SnippetRecord]
    lines: Mapping[tuple[str, int], PatternLine]


def build_note_spans(
    records: Sequence[SnippetRecord],
    dialect: DialectMap,
    skip_lines: frozenset[tuple[str, int]],
    max_span_words: int = MAX_SPAN_WORDS,
) -> NoteSpans:
    """Every detection span (``spans.line_spans``) of every line of ``records``, except ``skip_lines``."""
    index = RhymeIndex(dialect)
    lines: dict[tuple[str, int], PatternLine] = {}
    for record in records:
        raw_lines = split_lines(record.raw_text)
        for line in snippet_phonetics(record).lines:
            if (record.id, line.line_index) in skip_lines or not line.words:
                continue
            pline = pattern_line(record, line, raw_lines)
            lines[(record.id, line.line_index)] = pline
            for span in line_spans(record.id, pline.words, dialect, max_span_words, record.tag_ids):
                index.insert(span.unit)
    return NoteSpans(index=index, records={r.id: r for r in records}, lines=lines)


@dataclass(frozen=True, slots=True)
class SlotRequest:
    id: str
    slot: PatternSlot
    front_k: int | None = None  # prefix mode: the request's slot k; None = each member's front length


@dataclass(frozen=True, slots=True)
class Ranked:
    found: SlotCandidate
    source: SourceName


def _words(text: str) -> tuple[str, ...]:
    return tuple(text.lower().split())


def repeats_member(text: str, member_words: Sequence[tuple[str, ...]]) -> bool:
    """The text is a member's text, or ends with it ("so steady" for the member "steady")."""
    words = _words(text)
    return any(words[len(words) - len(m) :] == m for m in member_words if 0 < len(m) <= len(words))


def repeats_member_front(text: str, member_words: Sequence[tuple[str, ...]]) -> bool:
    """Prefix mode: the text is a member's text, or starts with it ("steady now" for "steady")."""
    words = _words(text)
    return any(words[: len(m)] == m for m in member_words if 0 < len(m) <= len(words))


def _source_rank(source: SourceName) -> int:
    match source:
        case "notes":
            return 0
        case "dictionary":
            return 1


def _dedupe_note_lines(found: Sequence[SlotCandidate], slot: Slot) -> list[SlotCandidate]:
    """One span per (snippet, line): best score, then fits the slot, then the longest, then the earliest."""
    best: dict[tuple[str | None, int | None], SlotCandidate] = {}

    def key(c: SlotCandidate) -> tuple[float, int, int, int, str]:
        words = (c.unit.word_end or 0) - (c.unit.word_offset or 0)
        return (-c.score, 0 if fits_slot(c.unit.stress, slot) else 1, -words, c.unit.word_offset or 0, c.unit.id)

    for c in found:
        line = (c.unit.snippet_id, c.unit.line_index)
        current = best.get(line)
        if current is None or key(c) < key(current):
            best[line] = c
    return list(best.values())


def rank_slot(
    slot: PatternSlot,
    dictionary: Sequence[SlotCandidate],
    notes: Sequence[SlotCandidate],
    front: bool = False,
) -> list[Ranked]:
    """Drop units whose text is or ends with (prefix mode: starts with) a member's text, keep one
    span per note line, then rank: shared prefix letters (spelling prefix only), score, mean member
    score, match depth, notes before dictionary, id."""
    member_words = [_words(m.unit.text) for m in slot.members]
    repeats = repeats_member_front if front else repeats_member
    fit = Slot(syllable_count=slot.syllable_count, stress=slot.stress)
    kept_notes = _dedupe_note_lines([c for c in notes if not repeats(c.unit.text, member_words)], fit)
    ranked = [Ranked(c, "notes") for c in kept_notes]
    ranked += [Ranked(c, "dictionary") for c in dictionary if not repeats(c.unit.text, member_words)]
    ranked.sort(
        key=lambda r: (
            -(r.found.prefix_letters or 0),
            -r.found.score,
            -r.found.mean,
            -r.found.match_depth,
            _source_rank(r.source),
            r.found.unit.id,
        )
    )
    return ranked


@dataclass(frozen=True, slots=True)
class SlotPage:
    candidates: list[PatternCandidateModel]
    total: int


@dataclass(frozen=True, slots=True)
class SuggestResult:
    pages: list[SlotPage]
    line_matches: list[LineMatchModel]
    line_match_total: int


@dataclass(frozen=True, slots=True)
class SuggestParams:
    snippet_id: str
    sources: frozenset[SourceName]
    min_score: float
    exclude: frozenset[str]
    weights: ScoreWeights | None
    limit: int
    offsets: Mapping[str, int]
    line_matches: bool
    line_match_limit: int
    line_match_offset: int
    prefix: PrefixQuery | None = None  # None = rhyme columns


@dataclass(frozen=True, slots=True)
class RankedSlots:
    """Every candidate of every slot in today's order, and the note hits used for line matches."""

    ranked: list[list[Ranked]]
    note_hits: list[list[SlotCandidate]]


def _prefix_found(indexes: PrefixIndexes | None, request: SlotRequest, query: PrefixQuery, exclude: frozenset[str]) -> list[SlotCandidate]:
    if indexes is None:
        return []
    if isinstance(query, SoundPrefix):
        query = SoundPrefix(min_score=query.min_score, k=request.front_k)
    members = [m.unit for m in request.slot.members]
    return [
        SlotCandidate(unit=m.unit, scores=m.scores, prefix_letters=m.prefix_letters)
        for m in common_front(indexes, members, query, exclude)
    ]


def rank_prefix_slots(
    slots: Sequence[SlotRequest],
    params: SuggestParams,
    query: PrefixQuery,
    notes: NoteSpans | None,
    dictionary: PrefixIndexes | None,
) -> RankedSlots:
    """Prefix columns: units sharing a front with every member; no note hits (no line matches)."""
    note_index = (
        PrefixIndexes.build(notes.index.units(), notes.index.dialect)
        if notes is not None and "notes" in params.sources
        else None
    )
    dictionary = dictionary if "dictionary" in params.sources else None
    ranked = [
        rank_slot(
            request.slot,
            _prefix_found(dictionary, request, query, params.exclude),
            _prefix_found(note_index, request, query, params.exclude),
            front=True,
        )
        for request in slots
    ]
    return RankedSlots(ranked=ranked, note_hits=[[] for _ in slots])


def rank_slots(
    slots: Sequence[SlotRequest],
    params: SuggestParams,
    notes: NoteSpans | None,
    dictionary: RhymeIndex | None,
    dictionary_prefix: PrefixIndexes | None = None,
) -> RankedSlots:
    if params.prefix is not None:
        return rank_prefix_slots(slots, params, params.prefix, notes, dictionary_prefix)
    ranked: list[list[Ranked]] = []
    note_hits: list[list[SlotCandidate]] = []
    for request in slots:
        slot = request.slot
        members = [m.unit for m in slot.members]
        note_found = (
            slot_candidates(notes.index, members, slot.k, params.min_score, params.exclude, params.weights)
            if notes is not None
            else []
        )
        note_hits.append(note_found)
        dict_found = (
            slot_candidates(dictionary, members, slot.k, params.min_score, params.exclude, params.weights)
            if dictionary is not None and "dictionary" in params.sources
            else []
        )
        ranked.append(rank_slot(slot, dict_found, note_found if "notes" in params.sources else []))
    return RankedSlots(ranked=ranked, note_hits=note_hits)


def page_slots(
    slots: Sequence[SlotRequest],
    ranked: RankedSlots,
    orders: Sequence[Sequence[Ordered[Ranked]]],
    params: SuggestParams,
    dialect: DialectMap,
    notes: NoteSpans | None,
) -> SuggestResult:
    """Each slot's page of ``orders`` (one ordered list per slot) and the window of line matches."""
    pages: list[SlotPage] = []
    for request, ordered in zip(slots, orders):
        offset = params.offsets.get(request.id, 0)
        page = ordered[offset : offset + params.limit]
        pages.append(
            SlotPage(
                candidates=[
                    pattern_candidate_model(
                        o.item.found,
                        o.item.source,
                        request.slot,
                        params.snippet_id,
                        _grid_of(o.item.found, notes) if o.item.source == "notes" else None,
                        o.similarity,
                    )
                    for o in page
                ],
                total=len(ordered),
            )
        )
    matches = (
        line_matches(slots, ranked.note_hits, notes, dialect, params.exclude) if params.line_matches and notes else []
    )
    window = matches[params.line_match_offset : params.line_match_offset + params.line_match_limit]
    return SuggestResult(pages=pages, line_matches=window, line_match_total=len(matches))


def compute(
    slots: Sequence[SlotRequest],
    params: SuggestParams,
    dialect: DialectMap,
    notes: NoteSpans | None,
    dictionary: RhymeIndex | None,
) -> SuggestResult:
    """Today's order: rank every slot and page it."""
    ranked = rank_slots(slots, params, notes, dictionary)
    return page_slots(slots, ranked, [rhyme_order(r) for r in ranked.ranked], params, dialect, notes)


def _grid_of(found: SlotCandidate, notes: NoteSpans | None) -> Mapping[str, object] | None:
    if notes is None or found.unit.snippet_id is None:
        return None
    record = notes.records.get(found.unit.snippet_id)
    return record.grid_data if record is not None else None


def line_matches(
    slots: Sequence[SlotRequest],
    note_hits: Sequence[Sequence[SlotCandidate]],
    notes: NoteSpans,
    dialect: DialectMap,
    exclude: frozenset[str],
) -> list[LineMatchModel]:
    """Note lines with at least 2 slots hit in slot order and word order (``line_match.best_hits``),
    ranked by slots hit, mean hit score, line unit id."""
    options: dict[tuple[str, int], list[HitOption]] = {}
    for slot_index, found in enumerate(note_hits):
        for c in found:
            unit = c.unit
            if unit.snippet_id is None or unit.line_index is None or unit.word_offset is None or unit.word_end is None:
                continue
            options.setdefault((unit.snippet_id, unit.line_index), []).append(
                HitOption(slot=slot_index, word_start=unit.word_offset, word_end=unit.word_end, score=c.score, unit_id=unit.id)
            )
    results: list[LineMatchModel] = []
    for (snippet_id, line_index), opts in options.items():
        if len({o.slot for o in opts}) < 2:
            continue
        line = notes.lines.get((snippet_id, line_index))
        record = notes.records.get(snippet_id)
        if line is None or record is None:
            continue
        unit = note_unit(snippet_id, line.phonetics, 0, dialect, record.tag_ids)
        if unit is None or unit.id in exclude:
            continue
        hits = best_hits(opts, len(line.words.words), len(slots))
        if len(hits) < 2:
            continue
        results.append(
            line_match_model(
                unit,
                line.text,
                record.grid_data,
                [
                    LineMatchHit(
                        slot_id=slots[h.slot].id,
                        word_start=h.word_start,
                        word_end=h.word_end,
                        text=line.display(h.word_start, h.word_end),
                        score=h.score,
                    )
                    for h in hits
                ],
            )
        )
    results.sort(key=lambda m: (-m.slots_hit, -m.score, m.unit.id))
    return results
