"""POST /api/nlp/rhyme-pattern/suggest with match="prefix": slot columns only, no line matches."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.services.phonetics import DEFAULT_DIALECT_MAP, unit_from_text
from app.services.phonetics.front import front_score, spelling_match, spelling_prefix, spelling_score
from app.services.rhyme_order import BAND_RANK

URL = "/api/nlp/rhyme-pattern/suggest"
RANGE = {"canvas_id": "c1", "snippet_id": "s-pre", "line_start": 0, "line_end": 3}
# VERSE: "my confidence is steady" / "conference in the city" / "she was confident and pretty"
MEMBERS = ("confidence", "conference", "confident")


def _span(line: int, start: int) -> dict:
    return {"line_index": line, "word_start": start, "word_end": start + 1}


FRONT_SLOT = {"id": "f", "members": [_span(0, 1), _span(1, 0), _span(2, 2)]}
END_SLOT = {"id": "e", "members": [_span(0, 3), _span(1, 3), _span(2, 4)]}  # steady / city / pretty


def _post(client: TestClient, **body) -> dict:
    res = client.post(URL, json={**RANGE, **body})
    assert res.status_code == 200, res.text
    return res.json()


def _front(a: str, b: str, k: int) -> float:
    ua, ub = (unit_from_text(t, DEFAULT_DIALECT_MAP) for t in (a, b))
    return front_score(ua.effective_pronunciation, ub.effective_pronunciation, k).score


def test_rhyme_mode_shape_is_unchanged(client: TestClient):
    body = _post(client, slots=[END_SLOT], line_matches=True)
    assert "match" not in body and "prefix_mode" not in body


def test_sound_columns_share_a_front_with_every_member(client: TestClient):
    body = _post(client, slots=[FRONT_SLOT, END_SLOT], match="prefix", min_score=0.5, limit=100, line_matches=True)
    assert body["match"] == "prefix" and "prefix_mode" not in body
    assert body["line_matches"] == [] and body["line_match_total"] == 0
    front, end = body["slots"]
    texts = [c["text"] for c in front["candidates"]]
    assert "confidential" in texts and "constant" in texts
    assert not set(MEMBERS) & set(texts)
    for c in front["candidates"]:
        # default depth: each member's front length (min(4, syllables) = 3)
        expected = [_front(m, c["text"], 3) for m in MEMBERS]
        assert c["member_scores"] == pytest.approx(expected)
        assert c["score"] == pytest.approx(min(expected)) and c["score"] >= 0.5
        assert c.get("prefix_letters") is None
        assert c["best_anchor_id"].startswith("pattern:s-pre:")
    assert front["total"] == len(front["candidates"])
    # steady / city / pretty share no first onset
    assert end["candidates"] == [] and end["total"] == 0


def test_slot_k_sets_the_front_depth(client: TestClient):
    body = _post(client, slots=[{**FRONT_SLOT, "k": 1}], match="prefix", min_score=0.5, limit=100)
    column = body["slots"][0]["candidates"]
    assert column
    for c in column:
        assert c["member_scores"] == pytest.approx([_front(m, c["text"], 1) for m in MEMBERS])


def test_notes_come_from_other_snippets_as_spans(client: TestClient):
    body = _post(client, slots=[FRONT_SLOT], match="prefix", min_score=0.5, sources=["notes"], limit=100)
    column = body["slots"][0]["candidates"]
    assert column and all(c["source"] == "notes" for c in column)
    assert all(c["snippet_id"] != "s-pre" for c in column)  # the pattern lines are skipped
    assert any(c["text"].split()[0] in {"constant", "contents", "conversation"} for c in column)


def test_spelling_columns(client: TestClient):
    body = _post(
        client, slots=[FRONT_SLOT], match="prefix", prefix_mode="spelling", min_prefix_letters=4, sources=["dictionary"],
        limit=100,
    )
    assert body["prefix_mode"] == "spelling"
    column = body["slots"][0]["candidates"]
    texts = {c["text"] for c in column}
    assert texts == {w for w in ("confidential", "comfort", "constant", "content", "contest") if all(spelling_match(m, w, 4) for m in MEMBERS)}
    assert texts == {"confidential"}
    for c in column:
        assert c["prefix_letters"] == min(spelling_prefix(m, c["text"]) for m in MEMBERS)
        assert c["member_scores"] == pytest.approx([spelling_score(m, c["text"]) for m in MEMBERS])
        assert c["match_depth"] == 0


def test_spelling_columns_rank_by_shared_letters(client: TestClient):
    body = _post(
        client, slots=[FRONT_SLOT], match="prefix", prefix_mode="spelling", min_prefix_letters=3, sources=["dictionary"],
        limit=100,
    )
    column = body["slots"][0]["candidates"]
    rows = [(c["text"], c["prefix_letters"], c["score"]) for c in column]
    assert rows[0][0] == "confidential"  # "conf" with every member; the rest share "con"
    shared = [r[1] for r in rows]
    assert shared == sorted(shared, reverse=True)
    for (_, a_shared, a_score), (_, b_shared, b_score) in zip(rows, rows[1:]):
        if a_shared == b_shared:
            assert a_score >= b_score


def test_offsets_page_a_prefix_column(client: TestClient):
    full = _post(client, slots=[FRONT_SLOT], match="prefix", min_score=0.5, limit=100)["slots"][0]
    page = _post(client, slots=[FRONT_SLOT], match="prefix", min_score=0.5, limit=1, offsets={"f": 1})["slots"][0]
    assert page["total"] == full["total"] >= 2
    assert [c["id"] for c in page["candidates"]] == [full["candidates"][1]["id"]]


def test_meaning_order(client: TestClient):
    body = _post(client, slots=[FRONT_SLOT], match="prefix", min_score=0.5, order="meaning", limit=100)
    assert body["order_applied"] == "meaning"
    column = body["slots"][0]["candidates"]
    assert column and all(isinstance(c["similarity"], float) for c in column)
    ranks = [BAND_RANK[c["band"]] for c in column]
    assert ranks == sorted(ranks)


def test_tag_filter_applies_to_prefix_notes(client: TestClient):
    body = _post(client, slots=[FRONT_SLOT], match="prefix", min_score=0.5, sources=["notes"], tag_filter="hook", limit=100)
    column = body["slots"][0]["candidates"]
    assert column and all(c["snippet_id"] == "s-pre-notes" for c in column)
