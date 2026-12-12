"""An in-memory repository with snippets for the rhyme map service and route tests."""

from __future__ import annotations

from tests.fakes import make_record
from tests.rhyme_pattern.fakes import FakePatternRepository

VERSE = "\n".join((
    "the city is pretty when the lights are low",
    "I'm feeling gritty but I'm moving slow",
    "nitty gritty in the afterglow",
    "witty and ready and I'm set to go",
))
INTERNAL = "you copy my flow but it's sloppy, can't top be"
PREFIX = "confidants with confidence\nI confide in the conflict, conscious of the cost"
GAPPED = "_\ncopy that\n_ _\n_ sloppy _"  # blank lines are not lines; rest-only lines are
LONG = "\n".join(f"line {i} steady" for i in range(17))


def map_repo() -> FakePatternRepository:
    repo = FakePatternRepository(canvases={"c1": "u1", "c2": "u1", "c-other": "u2"})
    records = [
        (make_record("s-verse", VERSE), {"c1"}),
        (make_record("s-internal", INTERNAL), {"c1"}),
        (make_record("s-prefix", PREFIX), {"c1"}),
        (make_record("s-gapped", GAPPED), {"c1"}),
        (make_record("s-long", LONG), {"c1"}),
        (make_record("s-raw", VERSE, with_phonetics=False), {"c1"}),
        (make_record("s-elsewhere", VERSE, canvas_id="c2"), {"c2"}),
        (make_record("s-foreign", VERSE, canvas_id="c-other"), {"c-other"}),
    ]
    for record, canvases in records:
        repo.snippets[record.id] = record
        repo.placements[record.id] = canvases
    return repo
