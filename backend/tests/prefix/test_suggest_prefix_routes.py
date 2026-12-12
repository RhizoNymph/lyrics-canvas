"""POST /api/nlp/rhyme-suggest with match="prefix" (sound and spelling) through the app."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.services.phonetics import DEFAULT_DIALECT_MAP, unit_from_text
from app.services.phonetics.front import front_score, spelling_match, spelling_prefix, spelling_score
from app.services.rhyme_order import BAND_RANK, band_of

URL = "/api/nlp/rhyme-suggest"


def _text(text: str) -> dict:
    return {"kind": "text", "text": text}


def _post(client: TestClient, **body) -> dict:
    res = client.post(URL, json={"canvas_id": "c1", **body})
    assert res.status_code == 200, res.text
    return res.json()


def _front(a: str, b: str, k: int) -> float:
    ua = unit_from_text(a, DEFAULT_DIALECT_MAP)
    ub = unit_from_text(b, DEFAULT_DIALECT_MAP)
    return front_score(ua.effective_pronunciation, ub.effective_pronunciation, k).score


def test_rhyme_mode_leaves_the_echo_off_the_wire(client: TestClient):
    body = _post(client, anchors=[_text("cat")], k=1, prefix_mode="spelling")
    assert "match" not in body and "prefix_mode" not in body
    assert all(c["prefix_letters"] is None for c in body["candidates"])


def test_sound_prefix_candidates_share_the_front(client: TestClient):
    body = _post(client, anchors=[_text("confidence")], match="prefix", k=2, min_score=0.5, limit=100)
    assert body["match"] == "prefix"
    assert "prefix_mode" not in body  # "sound" is the default echo, left off the wire
    texts = [c["text"] for c in body["candidates"]]
    assert "confident" in texts and "conference" in texts
    assert "confidence" not in texts  # identical text
    assert "cat" not in texts and "rain" not in texts
    for c in body["candidates"]:
        assert c["score"] == pytest.approx(_front("confidence", c["text"], 2))
        assert c["score"] >= 0.5
        assert c["band"] == band_of(c["score"])
        assert c["prefix_letters"] is None
        assert c["best_anchor_id"] == body["anchors"][0]["id"]
    assert body["total"] == len(body["candidates"])
    keys = [(-c["score"], -c["match_depth"]) for c in body["candidates"]]
    assert keys == sorted(keys)


def test_sound_prefix_notes_are_single_words(client: TestClient):
    body = _post(client, anchors=[_text("constantly")], match="prefix", k=2, min_score=0.5, sources=["notes"], limit=100)
    notes = [c for c in body["candidates"] if c["source"] == "notes"]
    assert notes, body
    constant = next(c for c in notes if c["text"] == "constant")
    assert constant["id"] == "note:s-pre-notes:0:1-2"
    assert constant["word_offset"] == 1 and constant["word_end"] == 2
    assert constant["grid_line"]["raw_text"] == "constant"
    assert all(len(c["text"].split()) == 1 for c in notes)


def test_spelling_prefix_sets_prefix_letters(client: TestClient):
    body = _post(client, anchors=[_text("Confidence")], match="prefix", prefix_mode="spelling", min_prefix_letters=4, limit=100)
    assert body["match"] == "prefix" and body["prefix_mode"] == "spelling"
    texts = {c["text"]: c for c in body["candidates"]}
    assert {"confident", "confidential", "conference"} <= set(texts)
    assert "confidence" not in texts and "constant" not in texts and "comfort" not in texts
    for c in body["candidates"]:
        assert spelling_match("Confidence", c["text"], 4)
        assert c["prefix_letters"] == spelling_prefix("Confidence", c["text"])
        assert c["score"] == pytest.approx(spelling_score("Confidence", c["text"]))
        assert c["match_depth"] == 0
        assert c["alignment"] == []
    assert texts["confident"]["prefix_letters"] == 8


def test_spelling_min_prefix_letters_longer_than_the_anchor(client: TestClient):
    body = _post(client, anchors=[_text("cat")], match="prefix", prefix_mode="spelling", min_prefix_letters=4)
    assert body["candidates"] == [] and body["total"] == 0


def test_spelling_ignores_min_score(client: TestClient):
    low = _post(client, anchors=[_text("rainbows")], match="prefix", prefix_mode="spelling", min_prefix_letters=3, min_score=0.0)
    high = _post(client, anchors=[_text("rainbows")], match="prefix", prefix_mode="spelling", min_prefix_letters=3, min_score=1.0)
    assert [c["id"] for c in low["candidates"]] == [c["id"] for c in high["candidates"]]
    assert "rain" in [c["text"] for c in low["candidates"]]


def test_every_anchor_must_share_the_front(client: TestClient):
    one = _post(client, anchors=[_text("confidence")], match="prefix", k=1, min_score=0.5, limit=100)
    two = _post(client, anchors=[_text("confidence"), _text("constantly")], match="prefix", k=1, min_score=0.5, limit=100)
    both = {c["text"] for c in two["candidates"]}
    assert both <= {c["text"] for c in one["candidates"]}
    for c in two["candidates"]:
        scores = [_front(a, c["text"], 1) for a in ("confidence", "constantly")]
        assert c["score"] == pytest.approx(min(scores))
    none = _post(client, anchors=[_text("confidence"), _text("rain")], match="prefix", k=1, min_score=0.5)
    assert none["candidates"] == []


def test_snippet_anchor_excludes_itself_and_rhythm_is_ignored(client: TestClient):
    anchor = {"kind": "snippet", "snippet_id": "s-pre", "line_index": 0, "word_start": 1, "word_end": 2}
    body = _post(client, anchors=[anchor], match="prefix", k=2, min_score=0.5, rhythm_fit=True, limit=100)
    assert body["anchors"][0]["text"] == "confidence"
    assert body["rhythm_applied"] is False and body["rhythm_unavailable_reason"] is None
    ids = [c["id"] for c in body["candidates"]]
    assert not any(i.startswith("note:s-pre:0:") for i in ids)  # the anchor's own line is skipped
    assert "confidence" not in [c["text"] for c in body["candidates"]]
    assert "note:s-pre:2:2-3" in ids  # "confident" on another line of the same snippet


def test_tag_filter_limits_notes(client: TestClient):
    body = _post(client, anchors=[_text("constantly")], match="prefix", min_score=0.5, sources=["notes"], tag_filter="hook")
    assert body["candidates"] and all(c["snippet_id"] == "s-pre-notes" for c in body["candidates"])
    body = _post(client, anchors=[_text("constantly")], match="prefix", min_score=0.5, sources=["notes"], tag_filter="!hook")
    assert all(c["snippet_id"] != "s-pre-notes" for c in body["candidates"])


def test_paging(client: TestClient):
    full = _post(client, anchors=[_text("confidence")], match="prefix", min_score=0.5, limit=100)
    assert full["total"] >= 4
    page = _post(client, anchors=[_text("confidence")], match="prefix", min_score=0.5, limit=2, offset=1)
    assert page["total"] == full["total"]
    assert [c["id"] for c in page["candidates"]] == [c["id"] for c in full["candidates"][1:3]]


def test_meaning_order(client: TestClient):
    body = _post(client, anchors=[_text("cats")], match="prefix", k=1, min_score=0.3, order="meaning", limit=100)
    assert body["order_applied"] == "meaning"
    rows = body["candidates"]
    assert rows and all(isinstance(c["similarity"], float) for c in rows)
    ranks = [BAND_RANK[c["band"]] for c in rows]
    assert ranks == sorted(ranks)


@pytest.mark.parametrize("letters", [1, 9])
def test_min_prefix_letters_bounds(client: TestClient, letters: int):
    res = client.post(URL, json={"canvas_id": "c1", "anchors": [_text("cat")], "match": "prefix", "min_prefix_letters": letters})
    assert res.status_code == 422
