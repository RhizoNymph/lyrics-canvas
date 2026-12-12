"""POST /api/word-bank/rhymes with match="prefix" ("Shares a prefix with"), fake bank."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.main import app
from app.services.phonetics import DEFAULT_DIALECT_MAP, unit_from_text
from app.services.phonetics.front import front_score, spelling_prefix, spelling_score
from app.services.rhyme_order import BAND_RANK, band_of

URL = "/api/word-bank/rhymes"
# bank: confidence, confident, Conference, con, cat, rain, rainbow, raining, 夜


@pytest.fixture
def bank(client: TestClient) -> TestClient:
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid.uuid4())
    return client


def _post(client: TestClient, **body) -> dict:
    res = client.post(URL, json=body)
    assert res.status_code == 200, res.text
    return res.json()


def _texts(body: dict) -> list[str]:
    return [m["word"]["text"] for m in body["matches"]]


def _front(a: str, b: str, k: int) -> float:
    ua, ub = (unit_from_text(t, DEFAULT_DIALECT_MAP) for t in (a, b))
    return front_score(ua.effective_pronunciation, ub.effective_pronunciation, k).score


def test_rhyme_mode_leaves_the_echo_off_the_wire(bank: TestClient):
    body = _post(bank, text="cat", k=1)
    assert "match" not in body and "prefix_mode" not in body
    assert all(m.get("prefix_letters") is None for m in body["matches"])


def test_sound_prefix_by_text(bank: TestClient):
    body = _post(bank, text="confidently", match="prefix", min_score=0.5, k=2)
    assert body["match"] == "prefix" and "prefix_mode" not in body
    texts = _texts(body)
    assert {"confidence", "confident", "Conference", "con"} <= set(texts)
    assert "cat" not in texts and "rain" not in texts
    for m in body["matches"]:
        assert m["score"] == pytest.approx(_front("confidently", m["word"]["text"], 2))
        assert m["band"] == band_of(m["score"])
        assert m.get("prefix_letters") is None
    keys = [(-m["score"], -m["match_depth"]) for m in body["matches"]]
    assert keys == sorted(keys)


def test_sound_prefix_by_word_id_excludes_the_anchor(bank: TestClient):
    anchor = next(w for w in bank.bank if w.text == "confidence")  # type: ignore[attr-defined]
    body = _post(bank, word_id=str(anchor.id), match="prefix", min_score=0.5)
    texts = _texts(body)
    assert "confidence" not in texts and "confident" in texts
    assert body["anchor"]["text"] == "confidence"


def test_typed_text_excludes_equal_text(bank: TestClient):
    texts = _texts(_post(bank, text="CONFIDENT", match="prefix", min_score=0.5))
    assert "confident" not in texts and "confidence" in texts


def test_min_score_applies_to_sound(bank: TestClient):
    low = _texts(_post(bank, text="confidence", match="prefix", min_score=0.3, k=3))
    high = _texts(_post(bank, text="confidence", match="prefix", min_score=0.99, k=3))
    assert set(high) < set(low)
    assert "con" in low and "con" not in high


def test_spelling_prefix(bank: TestClient):
    body = _post(bank, text="Rainy", match="prefix", prefix_mode="spelling", min_prefix_letters=4)
    assert body["prefix_mode"] == "spelling"
    assert set(_texts(body)) == {"rain", "rainbow", "raining"}
    for m in body["matches"]:
        assert m["prefix_letters"] == spelling_prefix("Rainy", m["word"]["text"]) == 4
        assert m["score"] == pytest.approx(spelling_score("Rainy", m["word"]["text"]))
        assert m["match_depth"] == 0
    assert _texts(body)[0] == "rain"  # 4 of 4 letters: score 1.0


def test_spelling_ranks_by_shared_letters(bank: TestClient):
    body = _post(bank, text="confidently", match="prefix", prefix_mode="spelling", min_prefix_letters=3)
    rows = [(m["word"]["text"], m["prefix_letters"]) for m in body["matches"]]
    # con scores 1.0 (all of it is prefix) but shares only 3 letters, so it comes last
    assert rows == [("confident", 9), ("confidence", 8), ("Conference", 4), ("con", 3)]
    assert [m["band"] for m in body["matches"]] == [band_of(m["score"]) for m in body["matches"]]


def test_spelling_ignores_min_score_and_works_without_a_pronunciation(bank: TestClient):
    body = _post(bank, text="rainbows", match="prefix", prefix_mode="spelling", min_prefix_letters=3, min_score=1.0)
    assert set(_texts(body)) == {"rain", "rainbow", "raining"}
    nonword = next(w for w in bank.bank if w.text == "夜")  # type: ignore[attr-defined]
    body = _post(bank, word_id=str(nonword.id), match="prefix", prefix_mode="spelling", min_prefix_letters=2)
    assert body["anchor"] == {"text": "夜", "rhyme_key": [], "syllable_count": 0}
    assert body["matches"] == []
    body = _post(bank, word_id=str(nonword.id), match="prefix")
    assert body["matches"] == []


def test_tag_filter_and_limit(bank: TestClient):
    body = _post(bank, text="rainy", match="prefix", prefix_mode="spelling", min_prefix_letters=3, tag_filter="x")
    assert set(_texts(body)) == {"rain", "rainbow", "raining"}
    body = _post(bank, text="rainy", match="prefix", prefix_mode="spelling", min_prefix_letters=3, limit=1)
    assert _texts(body) == ["rain"]


def test_meaning_order(bank: TestClient):
    body = _post(bank, text="confidently", match="prefix", min_score=0.3, order="meaning", limit=2)
    assert body["order_applied"] == "meaning"
    assert len(body["matches"]) == 2
    ranks = [BAND_RANK[m["band"]] for m in body["matches"]]
    assert ranks == sorted(ranks)
    assert all(isinstance(m["similarity"], float) for m in body["matches"])
