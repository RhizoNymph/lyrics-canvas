"""Candidate spans of the selected lines, per mode, on every line at every position.

- Rhyme: every detection span (``pattern.spans.line_spans``: 1..2 words, function words never
  alone except a stressed line-final one). Key = the last word.
- Sound prefix: single content words and 2-word spans starting on a content word. Key = the
  first word.
- Spelling prefix: single content words. Key = the word.

Candidate ids are positions in the returned tuple (reading order: line, start, length).
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.services.phonetics.dialect import DialectMap
from app.services.phonetics.map.types import MapCandidate, MapLine
from app.services.phonetics.pattern.spans import build_span, is_function_word, line_spans
from app.services.phonetics.pattern.types import PatternSpan
from app.services.phonetics.score import MAX_K

_NOT_LETTERS = re.compile(r"[^\w']+|_")


def word_key(text: str, *, last: bool = True) -> str:
    """The last (or first) word of ``text``, lowercased, punctuation removed (apostrophes inside kept)."""
    words = [w for w in (_NOT_LETTERS.sub("", word).strip("'") for word in text.lower().split()) if w]
    if not words:
        return ""
    return words[-1] if last else words[0]


def _candidate(id: int, line: MapLine, span: PatternSpan, *, last: bool, k: int) -> MapCandidate:
    pos = span.pos
    anchor = pos.word_end - 1 if last else pos.word_start
    return MapCandidate(
        id=id,
        pos=pos,
        unit=span.unit,
        text=line.display(pos.word_start, pos.word_end),
        key=word_key(line.token(anchor)) or word_key(span.unit.text, last=last),
        k=k,
    )


def _link_shorter(cands: list[MapCandidate], *, last: bool) -> tuple[MapCandidate, ...]:
    """Point every 2-word span at the 1-word candidate of its key word."""
    singles = {(c.pos.line_index, c.pos.word_start): c.id for c in cands if c.pos.word_count == 1}
    linked: list[MapCandidate] = []
    for c in cands:
        if c.pos.word_count > 1:
            word = c.pos.word_end - 1 if last else c.pos.word_start
            shorter = singles.get((c.pos.line_index, word))
            if shorter is not None:
                c = MapCandidate(c.id, c.pos, c.unit, c.text, c.key, c.k, shorter)
        linked.append(c)
    return tuple(linked)


def rhyme_candidates(lines: Sequence[MapLine], snippet_id: str, dialect: DialectMap) -> tuple[MapCandidate, ...]:
    cands: list[MapCandidate] = []
    for line in lines:
        for span in line_spans(snippet_id, line.words, dialect):
            cands.append(_candidate(len(cands), line, span, last=True, k=span.k))
    return _link_shorter(cands, last=True)


def _content(line: MapLine, index: int) -> bool:
    word = line.words.words[index]
    return bool(word.syllables) and not is_function_word(word)


def _front_spans(
    lines: Sequence[MapLine], snippet_id: str, dialect: DialectMap, max_words: int
) -> tuple[MapCandidate, ...]:
    cands: list[MapCandidate] = []
    for line in lines:
        n = len(line.words.words)
        for start in range(n):
            if not _content(line, start):
                continue
            for end in range(start + 1, min(n, start + max_words) + 1):
                if not line.words.words[end - 1].syllables:
                    continue
                span = build_span(snippet_id, line.words, start, end, dialect)
                if span is None:
                    continue
                k = max(1, min(MAX_K, span.unit.syllable_count))
                cands.append(_candidate(len(cands), line, span, last=False, k=k))
    return _link_shorter(cands, last=False)


def sound_candidates(lines: Sequence[MapLine], snippet_id: str, dialect: DialectMap) -> tuple[MapCandidate, ...]:
    return _front_spans(lines, snippet_id, dialect, 2)


def spelling_candidates(lines: Sequence[MapLine], snippet_id: str, dialect: DialectMap) -> tuple[MapCandidate, ...]:
    return _front_spans(lines, snippet_id, dialect, 1)
