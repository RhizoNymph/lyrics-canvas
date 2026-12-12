"""Wire models for the rhyme map, prefix match options and ranked sets (docs/features/rhyme_map.md)."""

import pytest
from pydantic import ValidationError

from app.schemas.rhyme import RhymeCandidateModel, RhymeSuggestRequest, RhymeSuggestResponse
from app.schemas.rhyme_map import (
    MAP_MIN_SCORE,
    MAX_MAP_GROUPS,
    MapGroupModel,
    MapMemberModel,
    RhymeMapErrorBody,
    RhymeMapErrorResponse,
    RhymeMapRequest,
    RhymeMapResponse,
)
from app.schemas.rhyme_pattern import (
    PatternCandidateModel,
    PatternSetModel,
    PatternSuggestRequest,
    PatternSuggestResponse,
    SetPickModel,
)
from app.schemas.word_bank import BankRhymeMatch, BankRhymesRequest, BankRhymesResponse

SUGGEST = {"canvas_id": "c1", "anchors": [{"kind": "text", "text": "door hinge"}]}
PATTERN = {
    "canvas_id": "c1",
    "snippet_id": "s1",
    "line_start": 0,
    "line_end": 2,
    "slots": [{"members": [{"line_index": 0, "word_start": 0, "word_end": 1}]}],
}
BANK = {"text": "hinge"}
MAP = {"canvas_id": "c1", "snippet_id": "s1", "line_start": 0, "line_end": 1}

REQUESTS = [(RhymeSuggestRequest, SUGGEST), (PatternSuggestRequest, PATTERN), (BankRhymesRequest, BANK), (RhymeMapRequest, MAP)]


def _candidate(**extra) -> dict:
    return {
        "id": "u1",
        "text": "fringe",
        "provenance": "dictionary",
        "ephemeral": False,
        "syllable_count": 1,
        "stress": "1",
        "rhyme_key": ["IH", "N", "JH"],
        "syllables": [{"onset": ["F", "R"], "nucleus": "IH", "coda": ["N", "JH"], "stress": 1}],
        "grid_line": {"cells": [], "syllable_count": 1, "raw_text": "fringe"},
        "score": 0.9,
        "match_depth": 1,
        "best_anchor_id": "a1",
        "fits_slot": True,
        "alignment": [],
        "source": "dictionary",
        "band": "strong",
        "similarity": None,
        **extra,
    }


# --- match options on every request ----------------------------------------------------------


@pytest.mark.parametrize(("model", "base"), REQUESTS, ids=lambda x: getattr(x, "__name__", ""))
def test_match_defaults(model, base):
    req = model.model_validate(base)
    assert req.match == "rhyme"
    assert req.prefix_mode == "sound"
    assert req.min_prefix_letters == 3


@pytest.mark.parametrize(("model", "base"), REQUESTS, ids=lambda x: getattr(x, "__name__", ""))
def test_match_fields_accept_prefix_modes(model, base):
    req = model.model_validate({**base, "match": "prefix", "prefix_mode": "spelling", "min_prefix_letters": 8})
    assert (req.match, req.prefix_mode, req.min_prefix_letters) == ("prefix", "spelling", 8)
    assert model.model_validate({**base, "min_prefix_letters": 2}).min_prefix_letters == 2


@pytest.mark.parametrize(("model", "base"), REQUESTS, ids=lambda x: getattr(x, "__name__", ""))
@pytest.mark.parametrize(
    "bad",
    [{"match": "slant"}, {"prefix_mode": "letters"}, {"min_prefix_letters": 1}, {"min_prefix_letters": 9}, {"match": None}],
)
def test_match_fields_reject_invalid(model, base, bad):
    with pytest.raises(ValidationError):
        model.model_validate({**base, **bad})


# --- response echoes keep current constructors working ---------------------------------------


def test_suggest_response_echo_defaults():
    resp = RhymeSuggestResponse(anchors=[], candidates=[], total=0, elapsed_ms=1.0, order_applied="rhyme")
    assert resp.match == "rhyme" and resp.prefix_mode == "sound"
    # defaults are left off the wire so rhyme responses keep their shape
    assert "match" not in resp.model_dump() and "prefix_mode" not in resp.model_dump()
    prefix = resp.model_copy(update={"match": "prefix", "prefix_mode": "spelling"})
    assert prefix.model_dump()["match"] == "prefix" and prefix.model_dump()["prefix_mode"] == "spelling"
    sound = RhymeSuggestResponse.model_validate({**prefix.model_dump(), "prefix_mode": "sound"})
    assert sound.model_dump()["match"] == "prefix" and "prefix_mode" not in sound.model_dump()
    # an omitted echo decodes to the default
    assert RhymeSuggestResponse.model_validate(resp.model_dump()).match == "rhyme"


def test_pattern_response_echo_and_sets_defaults():
    resp = PatternSuggestResponse(slots=[], line_matches=[], line_match_total=0, elapsed_ms=1.0, order_applied="rhyme")
    assert resp.match == "rhyme" and resp.prefix_mode == "sound"
    assert resp.sets == []
    assert "sets" not in resp.model_dump() and "match" not in resp.model_dump()
    assert PatternSuggestResponse(
        slots=[], line_matches=[], line_match_total=0, elapsed_ms=1.0, order_applied="rhyme", match="prefix", prefix_mode="spelling"
    ).prefix_mode == "spelling"


def test_bank_response_echo_defaults():
    resp = BankRhymesResponse(anchor={"text": "x", "rhyme_key": [], "syllable_count": 0}, matches=[], order_applied="rhyme")
    assert resp.match == "rhyme" and resp.prefix_mode == "sound"


# --- prefix_letters on candidates -------------------------------------------------------------


def test_candidate_prefix_letters_defaults_to_none():
    assert RhymeCandidateModel.model_validate(_candidate()).prefix_letters is None
    assert RhymeCandidateModel.model_validate(_candidate(prefix_letters=4)).prefix_letters == 4
    pc = PatternCandidateModel.model_validate(_candidate(member_scores=[0.9], prefix_letters=3))
    assert pc.prefix_letters == 3


def test_bank_match_prefix_letters():
    word = {"id": "w1", "text": "fringe", "tags": [], "created_at": "2026-12-12T00:00:00Z", "version": 1}
    base = {"word": word, "score": 0.9, "match_depth": 1, "band": "strong", "similarity": None}
    assert BankRhymeMatch.model_validate(base).prefix_letters is None
    assert BankRhymeMatch.model_validate({**base, "prefix_letters": 5}).prefix_letters == 5


# --- sets --------------------------------------------------------------------------------------


def test_sets_request_defaults_and_bounds():
    req = PatternSuggestRequest.model_validate(PATTERN)
    assert req.sets is True and req.set_limit == 20
    assert PatternSuggestRequest.model_validate({**PATTERN, "sets": False, "set_limit": 50}).set_limit == 50
    assert PatternSuggestRequest.model_validate({**PATTERN, "set_limit": 1}).set_limit == 1
    for bad in (0, 51):
        with pytest.raises(ValidationError):
            PatternSuggestRequest.model_validate({**PATTERN, "set_limit": bad})


def test_set_model_round_trip():
    pick = SetPickModel(slot_id="s0", candidate=PatternCandidateModel.model_validate(_candidate(member_scores=[0.9])))
    s = PatternSetModel(picks=[pick], score=0.9, weakest=0.9, mean=0.9, fits=1, band="strong", similarity=None)
    again = PatternSetModel.model_validate(s.model_dump())
    assert again == s
    with pytest.raises(ValidationError):
        PatternSetModel(picks=[pick], score=0.9, weakest=0.9, mean=0.9, fits=-1, band="strong", similarity=None)


# --- rhyme map ---------------------------------------------------------------------------------


def test_map_request_defaults():
    req = RhymeMapRequest.model_validate(MAP)
    assert req.min_score == MAP_MIN_SCORE == 0.75
    assert req.weights is None and req.dialect is None


@pytest.mark.parametrize(
    "bad",
    [
        {"canvas_id": ""},
        {"snippet_id": ""},
        {"line_start": -1},
        {"line_end": -1},
        {"min_score": 0.29},
        {"min_score": 1.01},
    ],
)
def test_map_request_rejects(bad):
    with pytest.raises(ValidationError):
        RhymeMapRequest.model_validate({**MAP, **bad})


def test_map_request_line_order_is_left_to_the_service():
    # 0 or >16 lines is map_range_invalid from the service, not a validation error
    RhymeMapRequest.model_validate({**MAP, "line_start": 3, "line_end": 3})
    RhymeMapRequest.model_validate({**MAP, "line_start": 0, "line_end": 40})


def _member(line: int, start: int) -> dict:
    return {
        "line_index": line,
        "word_start": start,
        "word_end": start + 1,
        "text": "x",
        "syllables": [{"cell_index": start, "word_index": start, "syllable_index": 0}],
    }


def _group(**extra) -> dict:
    return {
        "id": "g0",
        "colour": 0,
        "label": "AE-T",
        "members": [_member(0, 1), _member(1, 2)],
        "cohesion": 0.9,
        "band": "strong",
        "syllable_count": 1,
        "lines_covered": 2,
        **extra,
    }


def test_map_group_valid_and_round_trips():
    g = MapGroupModel.model_validate(_group())
    assert MapGroupModel.model_validate(g.model_dump()) == g
    assert g.members[0].prefix_letters is None
    assert MapMemberModel.model_validate({**_member(0, 0), "prefix_letters": 4}).prefix_letters == 4


@pytest.mark.parametrize(
    "bad",
    [
        {"band": "loose"},
        {"colour": -1},
        {"colour": MAX_MAP_GROUPS},
        {"members": [_member(0, 1)]},
        {"syllable_count": 0},
        {"lines_covered": 0},
    ],
)
def test_map_group_rejects(bad):
    with pytest.raises(ValidationError):
        MapGroupModel.model_validate(_group(**bad))


def test_map_member_needs_a_syllable():
    with pytest.raises(ValidationError):
        MapMemberModel.model_validate({**_member(0, 0), "syllables": []})
    with pytest.raises(ValidationError):
        MapMemberModel.model_validate({**_member(0, 0), "syllables": [{"cell_index": -1, "word_index": 0, "syllable_index": 0}]})


def test_map_response_shape():
    resp = RhymeMapResponse(lines=[], groups=[MapGroupModel.model_validate(_group())], match="rhyme", prefix_mode="sound", elapsed_ms=2.5)
    dumped = resp.model_dump()
    assert set(dumped) == {"lines", "groups", "match", "prefix_mode", "elapsed_ms"}
    with pytest.raises(ValidationError):
        RhymeMapResponse(lines=[], groups=[], prefix_mode="sound", elapsed_ms=1.0)  # match is required
    with pytest.raises(ValidationError):
        RhymeMapResponse(
            lines=[], groups=[_group(id=f"g{i}") for i in range(MAX_MAP_GROUPS + 1)], match="rhyme", prefix_mode="sound", elapsed_ms=1.0
        )


def test_map_error_body():
    body = RhymeMapErrorBody(error="map_range_invalid", message="select 1..16 lines")
    assert RhymeMapErrorResponse(detail=body).model_dump() == {"detail": {"error": "map_range_invalid", "message": "select 1..16 lines"}}
    with pytest.raises(ValidationError):
        RhymeMapErrorBody(error="pattern_range_invalid", message="x")
