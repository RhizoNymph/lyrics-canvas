"""The shared prefix vectors (spec/prefix_vectors.json): generated from the Python reference by
scripts/gen_prefix_vectors.py with real CMU pronunciations under the default dialect map."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.phonetics import DEFAULT_DIALECT_MAP, pronounce
from app.services.phonetics.front import front_score, spelling_prefix, spelling_score

VECTORS_PATH = Path(__file__).resolve().parents[3] / "spec" / "prefix_vectors.json"
VECTORS = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def _id(case: dict) -> str:
    return f"{case['a']}/{case['b']}" + (f"@{case['k']}" if "k" in case else "")


def test_version_and_coverage():
    assert VECTORS["version"] == 1
    sound = {(c["a"], c["b"]) for c in VECTORS["sound"]}
    for pair in [("confidants", "confidence"), ("capital", "capitol"), ("construct", "conscious"), ("bat", "cat"), ("bat", "bit"), ("con", "confidence")]:
        assert pair in sound, pair
    assert {c["k"] for c in VECTORS["sound"]} == {1, 2, 3, 4}
    assert VECTORS["spelling"]


@pytest.mark.parametrize("case", VECTORS["sound"], ids=_id)
def test_sound_vectors(case):
    a = DEFAULT_DIALECT_MAP.apply(pronounce(case["a"]))
    b = DEFAULT_DIALECT_MAP.apply(pronounce(case["b"]))
    result = front_score(a, b, case["k"])
    assert round(result.score, 4) == case["score"]
    assert result.match_depth == case["match_depth"]


@pytest.mark.parametrize("case", VECTORS["spelling"], ids=_id)
def test_spelling_vectors(case):
    assert spelling_prefix(case["a"], case["b"]) == case["shared"]
    assert round(spelling_score(case["a"], case["b"]), 4) == case["score"]


def test_hand_checked_anchors():
    by_pair = {(c["a"], c["b"], c["k"]): c for c in VECTORS["sound"]}
    assert by_pair[("confidants", "confidence", 2)]["score"] == 1.0
    assert by_pair[("confidants", "confidence", 3)]["score"] >= 0.9
    assert by_pair[("capital", "capitol", 3)]["score"] >= 0.9
    for k in (1, 2):
        assert by_pair[("bat", "cat", k)]["score"] == 0.0
        assert by_pair[("bat", "bit", k)]["score"] == 0.0
