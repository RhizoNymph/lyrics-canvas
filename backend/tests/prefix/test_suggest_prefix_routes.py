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
    assert all(c.get("prefix_letters") is None for c in body["candidates"])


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
        assert c.get("prefix_letters") is None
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


def test_any_anchor_matches_and_the_best_one_scores(client: TestClient):
    """As in rhyme mode: at least one anchor, the best anchor's score and id."""
    anchors = ("confidence", "rain")
    body = _post(client, anchors=[_text(a) for a in anchors], match="prefix", k=2, min_score=0.5, limit=100)
    ids = {a["text"]: a["id"] for a in body["anchors"]}
    texts = {c["text"] for c in body["candidates"]}
    assert {"confident", "rainbow"} <= texts
    assert not {"confidence", "rain"} & texts
    for c in body["candidates"]:
        scores = {a: _front(a, c["text"], 2) for a in anchors}
        best = max(anchors, key=lambda a: scores[a])
        assert c["score"] == pytest.approx(scores[best])
        assert c["best_anchor_id"] == ids[best]
    one = _post(client, anchors=[_text("confidence")], match="prefix", k=2, min_score=0.5, limit=100)
    assert {c["text"] for c in one["candidates"]} < texts


def test_spelling_ranks_by_shared_letters(client: TestClient):
    body = _post(
        client, anchors=[_text("confidently")], match="prefix", prefix_mode="spelling", min_prefix_letters=3,
        sources=["dictionary"], limit=100,
    )
    rows = [(c["text"], c["prefix_letters"], c["score"]) for c in body["candidates"]]
    # confident and confidential share 9 letters (scores 1.0, 0.75), confidence 8, conference 4, "con" words 3
    assert [(r[0], r[1]) for r in rows[:3]] == [("confident", 9), ("confidential", 9), ("confidence", 8)]
    shared = [r[1] for r in rows]
    assert shared == sorted(shared, reverse=True)
    # within equal shared letters, spelling_score decides
    for (_, a_shared, a_score), (_, b_shared, b_score) in zip(rows, rows[1:]):
        if a_shared == b_shared:
            assert a_score >= b_score
    # bands still come from spelling_score
    assert all(c["band"] == band_of(c["score"]) for c in body["candidates"])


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


def test_spelling_meaning_order_bands_by_spelling_score(client: TestClient):
    body = _post(
        client, anchors=[_text("confidently")], match="prefix", prefix_mode="spelling", min_prefix_letters=3,
        order="meaning", limit=100,
    )
    assert body["order_applied"] == "meaning"
    ranks = [BAND_RANK[c["band"]] for c in body["candidates"]]
    assert ranks == sorted(ranks)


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
