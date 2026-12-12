"""Request match options (``match`` / ``prefix_mode`` / ``min_prefix_letters``) to engine queries.

Shared by rhyme-suggest, pattern suggest and word bank rhymes (docs/features/rhyme_map.md#match-options).
"""

from __future__ import annotations

from app.schemas.rhyme import MatchOptions, PrefixMode
from app.services.phonetics.prefix import PrefixQuery, SoundPrefix, SpellingPrefix


def prefix_query(req: MatchOptions, *, min_score: float, k: int | None) -> PrefixQuery | None:
    """The request's prefix query, or None for ``match="rhyme"``. Sound uses ``min_score`` and
    depth ``k`` (None: each anchor's front length); spelling only ``min_prefix_letters``."""
    match req.match:
        case "rhyme":
            return None
        case "prefix":
            match req.prefix_mode:
                case "sound":
                    return SoundPrefix(min_score=min_score, k=k)
                case "spelling":
                    return SpellingPrefix(min_letters=req.min_prefix_letters)
    raise AssertionError(req.match)


def applied_prefix_mode(req: MatchOptions) -> PrefixMode:
    """The echoed ``prefix_mode``: the request's in prefix mode, the default when it is ignored."""
    return req.prefix_mode if req.match == "prefix" else "sound"
