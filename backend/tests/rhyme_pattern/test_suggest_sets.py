"""Ranked sets in POST /api/nlp/rhyme-pattern/suggest at the service level (fake repository and dictionary)."""

import pytest

from app.schemas.rhyme_pattern import PatternSuggestRequest
from app.services import rhyme_pattern_service as svc
from app.services.rhyme_order import BAND_RANK, band_of
from app.services.rhyme_pattern.sets import MAX_PICK_REUSE, SET_TOP, last_word, set_score
from tests.meaning.fakes import meaning_service

from .fakes import fake_dictionary_index, pattern_repo


def _span(line: int, start: int, end: int | None = None) -> dict:
    return {"line_index": line, "word_start": start, "word_end": start + 1 if end is None else end}


STEADY = {"id": "s0", "members": [_span(0, 3), _span(1, 0), _span(2, 0)]}
EH_ER = {"id": "s1", "members": [_span(0, 6), _span(1, 4), _span(2, 4)]}
END = {"id": "s2", "members": [_span(0, 7), _span(1, 5), _span(2, 5)]}


def _req(**patch) -> PatternSuggestRequest:
    base = {"canvas_id": "c1", "snippet_id": "s-verse", "line_start": 0, "line_end": 3, "slots": [STEADY, EH_ER, END], "limit": 100}
    return PatternSuggestRequest.model_validate({**base, **patch})


async def _run(req: PatternSuggestRequest, meaning=None):
    return await svc.suggest(req, "u1", pattern_repo(), dictionary=fake_dictionary_index, meaning=meaning)


def _pick_ids(s) -> list[str]:
    return [p.candidate.id for p in s.picks]


async def test_sets_on_by_default_one_pick_per_slot_in_slot_order():
    res = await _run(_req())
    assert res.sets
    assert len(res.sets) <= 20
    for s in res.sets:
        assert [p.slot_id for p in s.picks] == ["s0", "s1", "s2"]


def _sound(c) -> tuple:
    return tuple((tuple(s.onset), s.nucleus, tuple(s.coda), s.stress) for s in c.syllables)


def _distinct_top(candidates) -> list:
    seen: set[tuple] = set()
    kept = []
    for c in candidates:
        if _sound(c) in seen:
            continue
        seen.add(_sound(c))
        kept.append(c)
        if len(kept) == SET_TOP:
            break
    return kept


async def test_picks_are_column_candidates_from_each_columns_distinct_top():
    res = await _run(_req())
    tops = [_distinct_top(r.candidates) for r in res.slots]
    for s in res.sets:
        for pick, top in zip(s.picks, tops):
            assert any(pick.candidate is c for c in top)


async def test_no_two_picks_across_sets_are_homophones_of_each_other_in_a_slot():
    res = await _run(_req(set_limit=50))
    for i in range(3):
        by_sound: dict[tuple, set[str]] = {}
        for s in res.sets:
            c = s.picks[i].candidate
            by_sound.setdefault(_sound(c), set()).add(c.id)
        assert all(len(ids) == 1 for ids in by_sound.values())


async def test_a_pick_repeats_in_at_most_two_sets_when_there_are_alternatives():
    res = await _run(_req(set_limit=5))
    counts: dict[str, int] = {}
    for s in res.sets:
        for p in s.picks:
            counts[p.candidate.text.lower()] = counts.get(p.candidate.text.lower(), 0) + 1
    assert max(counts.values()) <= MAX_PICK_REUSE


async def test_set_fields_follow_the_formula():
    res = await _run(_req())
    for s in res.sets:
        scores = [p.candidate.score for p in s.picks]
        fits = sum(p.candidate.fits_slot for p in s.picks)
        assert s.weakest == min(scores)
        assert s.mean == pytest.approx(sum(scores) / len(scores), abs=1e-4)
        assert s.fits == fits
        assert s.score == round(set_score(scores, fits), 4)
        assert s.band == band_of(s.weakest)
        assert s.similarity is None


async def test_rhyme_order_score_weakest_ids_within_the_diverse_walk():
    res = await _run(_req(set_limit=5))  # few enough that the walk never needs fills
    keys = [(-s.score, -s.weakest, tuple(_pick_ids(s))) for s in res.sets]
    assert keys == sorted(keys)


async def test_no_set_repeats_a_word():
    res = await _run(_req())
    for s in res.sets:
        texts = [p.candidate.text.lower() for p in s.picks]
        words = [last_word(p.candidate.text) for p in s.picks]
        assert len(set(texts)) == len(texts)
        assert len(set(words)) == len(words)


async def test_sets_ignore_paging_and_offsets():
    full = await _run(_req())
    paged = await _run(_req(limit=1, offsets={"s0": 3, "s1": 5}))
    assert [_pick_ids(s) for s in paged.sets] == [_pick_ids(s) for s in full.sets]
    assert paged.sets == full.sets


async def test_set_limit():
    res = await _run(_req(set_limit=3))
    assert len(res.sets) == 3
    assert [_pick_ids(s) for s in res.sets] == [_pick_ids(s) for s in (await _run(_req())).sets][:3]


async def test_sets_false_means_no_sets():
    res = await _run(_req(sets=False))
    assert res.sets == []
    assert "sets" not in res.model_dump()


async def test_a_slot_without_candidates_means_no_sets():
    excluded: list[str] = []
    res = await _run(_req())
    while res.slots[2].total:  # excluding a note span can surface another span of the same line
        excluded += [c.id for c in res.slots[2].candidates]
        res = await _run(_req(exclude_ids=excluded))
    assert res.slots[0].total and res.slots[1].total
    assert res.sets == []


async def test_single_slot_sets_are_its_top_candidates():
    res = await _run(_req(slots=[STEADY], set_limit=50))
    top = _distinct_top(res.slots[0].candidates)
    assert len(res.sets) == len(top)
    assert {s.picks[0].candidate.id for s in res.sets} == {c.id for c in top}


async def test_meaning_order_sets_by_band_then_similarity():
    service, _ = meaning_service()
    res = await _run(_req(order="meaning", set_limit=5), meaning=service)
    assert res.order_applied == "meaning"
    assert res.sets
    for s in res.sets:
        sims = [p.candidate.similarity for p in s.picks]
        assert all(v is not None for v in sims)
        assert s.similarity == pytest.approx(sum(sims) / len(sims), abs=1e-4)
    keys = [(BAND_RANK[s.band], -s.similarity, -s.score) for s in res.sets]
    assert keys == sorted(keys)


async def test_meaning_fallback_orders_sets_by_rhyme():
    res = await _run(_req(order="meaning", set_limit=5))  # no meaning service: falls back
    assert res.order_applied == "rhyme"
    assert all(s.similarity is None for s in res.sets)
    keys = [(-s.score, -s.weakest, tuple(_pick_ids(s))) for s in res.sets]
    assert keys == sorted(keys)
