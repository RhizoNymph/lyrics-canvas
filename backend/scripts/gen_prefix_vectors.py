"""Write spec/prefix_vectors.json from the Python reference (app/services/phonetics/front.py).

Run from backend/:  python -m scripts.gen_prefix_vectors
Sound cases use real CMU pronunciations under the default dialect map; scores are rounded to 4
decimals. tests/phonetics/test_prefix_vectors.py fails whenever the file drifts from the reference.
Each case is one line of JSON so diffs stay readable.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.services.phonetics import DEFAULT_DIALECT_MAP, pronounce
from app.services.phonetics.front import front_score, spelling_prefix, spelling_score

OUT = Path(__file__).resolve().parents[2] / "spec" / "prefix_vectors.json"

# (a, b, ks)
SOUND_PAIRS: tuple[tuple[str, str, tuple[int, ...]], ...] = (
    ("confidants", "confidence", (1, 2, 3, 4)),
    ("capital", "capitol", (1, 2, 3, 4)),
    ("construct", "conscious", (1, 2)),  # gate: CMU reduces con- in construct to AH
    ("confidence", "confident", (2, 3)),
    ("constant", "consonant", (1, 2, 3)),
    ("con", "confidence", (1, 2, 3, 4)),  # short vs long: padding
    ("butter", "button", (1, 2, 3)),  # deepest coda excluded
    ("elephant", "elegant", (2, 3, 4)),
    ("other", "utter", (1, 2)),  # vowel-initial: empty onsets match
    ("abstract", "absolute", (1, 2, 3)),  # vowel-initial
    ("apple", "applause", (1, 2)),  # vowel-initial gate failure (AE / AH)
    ("bat", "cat", (1, 2)),  # gate: onset
    ("bat", "bit", (1, 2)),  # gate: vowel
    ("monster", "monday", (1, 2)),  # gate: AA / AH
    ("remember", "remind", (1, 2)),  # gate: IH / IY
    ("pocket", "pocketbook", (2, 3, 4)),
    ("dinner", "dinosaur", (1, 2, 3)),
    ("travel", "traveler", (2, 3)),
    ("sky", "skyline", (1, 2)),
    ("strong", "strong", (1, 4)),
)

SPELLING_PAIRS: tuple[tuple[str, str], ...] = (
    ("confidants", "confidence"),
    ("capital", "capitol"),
    ("construct", "conscious"),
    ("con", "confidence"),
    ("bat", "cat"),
    ("Don't", "donut"),
    ("well-known", "wellness"),
    ("New York", "newspaper"),
    ("ROCK'N'ROLL", "rockstar"),
    ("café", "cafeteria"),
    ("strong", "Strong"),
    ("", "abc"),
)


def _sound_case(a: str, b: str, k: int) -> dict[str, object]:
    pa = DEFAULT_DIALECT_MAP.apply(pronounce(a))
    pb = DEFAULT_DIALECT_MAP.apply(pronounce(b))
    result = front_score(pa, pb, k)
    return {"a": a, "b": b, "k": k, "score": round(result.score, 4), "match_depth": result.match_depth}


def _spelling_case(a: str, b: str) -> dict[str, object]:
    return {"a": a, "b": b, "shared": spelling_prefix(a, b), "score": round(spelling_score(a, b), 4)}


def render() -> str:
    sound = [_sound_case(a, b, k) for a, b, ks in SOUND_PAIRS for k in ks]
    spelling = [_spelling_case(a, b) for a, b in SPELLING_PAIRS]

    def rows(cases: list[dict[str, object]]) -> str:
        return ",\n".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in cases)

    return f'{{\n"version": 1,\n"sound": [\n{rows(sound)}\n],\n"spelling": [\n{rows(spelling)}\n]\n}}\n'


def main() -> None:
    OUT.write_text(render(), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
