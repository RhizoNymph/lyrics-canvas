"""rhyme_map_service: loading, range checks, modes, wire models, logging."""

import logging

import pytest

from app.schemas.rhyme_map import RhymeMapRequest
from app.services import rhyme_map_service
from app.services.phonetics.front import DEFAULT_FRONT_WEIGHTS
from app.services.phonetics.map import RhymeMode, SoundMode, SpellingMode
from app.services.phonetics.score import DEFAULT_WEIGHTS, ScoreWeights
from app.services.rhyme_map_service import MapErrorCode, MapRangeInvalidError, mode_of, rhyme_map
from app.services.rhyme_suggest_service import CanvasNotFoundError, SnippetNotFoundError

from .fakes import map_repo


def _req(**over) -> RhymeMapRequest:
    body = {"canvas_id": "c1", "snippet_id": "s-verse", "line_start": 0, "line_end": 4, **over}
    return RhymeMapRequest.model_validate(body)


async def _run(**over):
    return await rhyme_map(_req(**over), "u1", map_repo())


async def test_verse_groups_and_lines():
    res = await _run()
    assert [line.line_index for line in res.lines] == [0, 1, 2, 3]
    assert res.match == "rhyme" and res.prefix_mode == "sound"
    assert res.elapsed_ms >= 0
    first = res.groups[0]
    assert first.id == "g0" and first.colour == 0
    assert [m.text for m in first.members] == ["city", "pretty", "gritty", "nitty", "witty"]
    assert first.lines_covered == 4 and first.band == "perfect"
    assert [g.id for g in res.groups] == [f"g{i}" for i in range(len(res.groups))]
    assert [g.colour for g in res.groups] == list(range(len(res.groups)))
    for group in res.groups:
        for m in group.members:
            cells = res.lines[m.line_index].grid_line.cells
            for ref in m.syllables:
                assert cells[ref.cell_index].word_index == ref.word_index
                assert m.word_start <= ref.word_index < m.word_end


async def test_single_line_internal_rhymes():
    res = await _run(snippet_id="s-internal", line_start=0, line_end=1)
    [group] = res.groups
    assert [m.text for m in group.members] == ["copy", "sloppy,", "top be"]
    assert group.syllable_count == 2 and group.lines_covered == 1


async def test_rests_and_empty_lines_in_range():
    res = await _run(snippet_id="s-gapped", line_start=0, line_end=4)
    assert len(res.lines) == 4
    [group] = res.groups
    copy, sloppy = group.members
    assert (copy.line_index, sloppy.line_index) == (1, 3)
    assert [s.cell_index for s in sloppy.syllables] == [1, 2]  # the leading rest is cell 0


async def test_snippet_without_stored_phonetics():
    assert (await _run(snippet_id="s-raw")).groups


async def test_sound_prefix_mode():
    res = await _run(snippet_id="s-prefix", line_start=0, line_end=2, match="prefix")
    assert res.match == "prefix" and res.prefix_mode == "sound"
    group = next(g for g in res.groups if g.members[0].text == "confidants")
    assert [m.text for m in group.members] == ["confidants", "confidence"]
    assert all(m.prefix_letters is None for m in group.members)


async def test_spelling_prefix_mode():
    res = await _run(snippet_id="s-prefix", line_start=0, line_end=2, match="prefix", prefix_mode="spelling")
    assert res.prefix_mode == "spelling"
    labels = {g.label: [m.text for m in g.members] for g in res.groups}
    assert labels == {"confide": ["confidence", "confide"], "conf": ["confidants", "conflict,"]}
    assert all(m.prefix_letters == len(g.label) for g in res.groups for m in g.members)
    res5 = await _run(snippet_id="s-prefix", line_start=0, line_end=2, match="prefix", prefix_mode="spelling",
                      min_prefix_letters=5)
    assert [g.label for g in res5.groups] == ["confide"]


async def test_min_score_raises_the_bar():
    res = await _run(min_score=0.95)
    assert res.groups and all(g.band == "perfect" for g in res.groups)


@pytest.mark.parametrize(
    "start,end",
    [(2, 2), (3, 1), (0, 5), (4, 5)],
)
async def test_range_invalid(start, end):
    with pytest.raises(MapRangeInvalidError) as info:
        await _run(line_start=start, line_end=end)
    assert info.value.code is MapErrorCode.range_invalid
    assert info.value.status == 422
    assert info.value.message


async def test_more_than_sixteen_lines():
    with pytest.raises(MapRangeInvalidError, match="at most 16"):
        await _run(snippet_id="s-long", line_start=0, line_end=17)
    assert len((await _run(snippet_id="s-long", line_start=1, line_end=17)).lines) == 16


async def test_range_without_words():
    with pytest.raises(MapRangeInvalidError, match="no words"):
        await _run(snippet_id="s-gapped", line_start=2, line_end=3)
    with pytest.raises(MapRangeInvalidError):
        await _run(snippet_id="s-gapped", line_start=0, line_end=1)  # a rest-only line


async def test_not_found():
    with pytest.raises(CanvasNotFoundError):
        await _run(canvas_id="c-other")
    with pytest.raises(CanvasNotFoundError):
        await _run(canvas_id="nope")
    with pytest.raises(SnippetNotFoundError):
        await _run(snippet_id="s-elsewhere")  # not placed on c1
    with pytest.raises(SnippetNotFoundError):
        await _run(snippet_id="s-foreign")
    with pytest.raises(SnippetNotFoundError):
        await _run(snippet_id="missing")


def test_mode_of():
    assert mode_of(_req()) == RhymeMode(min_score=0.75, weights=DEFAULT_WEIGHTS)
    weighted = mode_of(_req(min_score=0.85, weights={"vowel": 1.0, "coda": 0.5, "onset": 0.0}))
    assert weighted == RhymeMode(min_score=0.85, weights=ScoreWeights(vowel=1.0, coda=0.5, onset=0.0))
    assert mode_of(_req(match="prefix")) == SoundMode(min_score=0.75, weights=DEFAULT_FRONT_WEIGHTS)
    assert mode_of(_req(match="prefix", prefix_mode="spelling", min_prefix_letters=4)) == SpellingMode(4)
    # prefix_mode and min_prefix_letters never change rhyme mode
    assert mode_of(_req(prefix_mode="spelling", min_prefix_letters=6)) == mode_of(_req())


async def test_logs_a_structured_line(caplog):
    caplog.set_level(logging.INFO, logger=rhyme_map_service.__name__)
    res = await _run()
    [record] = [r for r in caplog.records if r.name == rhyme_map_service.__name__]
    message = record.getMessage()
    assert message.startswith("rhyme_map snippet=s-verse lines=4 ")
    assert f"groups={len(res.groups)} " in message
    assert f"members={sum(len(g.members) for g in res.groups)} " in message
    assert "elapsed_ms=" in message and "match=rhyme" in message
