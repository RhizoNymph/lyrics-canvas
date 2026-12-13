"""One app client for the three prefix endpoints: fake snippets, fake dictionary, fake bank, fake embedder."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.api.embeddings import get_meaning_service
from app.db.database import get_db
from app.main import app
from app.services import rhyme_pattern_service, rhyme_suggest_service
from app.services.word_bank import service as bank_service
from tests.fakes import FakeDictionary, make_record
from tests.meaning.fakes import FakeStore, meaning_service
from tests.rhyme_pattern.fakes import fake_dictionary_index, fake_dictionary_prefix, pattern_repo

USER = "u1"

PREFIX_WORDS = (
    "confidence", "confident", "confidential", "conference", "content", "contest", "constant", "comfort",
    "common", "cat", "cap", "captain", "rain", "rainbow", "raining", "steady", "city", "pretty", "pressure",
)

# s-pre: the pattern range (3 lines); s-pre-notes: note words for prefix candidates
VERSE = "my confidence is steady\nconference in the city\nshe was confident and pretty"
NOTES = "a constant conversation\nthe contents of the box\nI saw a black cat in the rain"

BANK = ("confidence", "confident", "Conference", "con", "cat", "rain", "rainbow", "raining", "夜")


def _bank_word(text: str) -> SimpleNamespace:
    return SimpleNamespace(id=uuid.uuid4(), text=text, tags=[], created_at=datetime(2026, 12, 1, tzinfo=timezone.utc), version=1)


def prefix_repo():
    repo = pattern_repo()
    for record, canvases in (
        (make_record("s-pre", VERSE), {"c1"}),
        (replace(make_record("s-pre-notes", NOTES, tags=("t-hook",)), tag_names=("hook",)), {"c1"}),
    ):
        repo.snippets[record.id] = record
        repo.placements[record.id] = canvases
    return repo


@pytest.fixture
def client(monkeypatch):
    repo = prefix_repo()
    monkeypatch.setattr(rhyme_suggest_service, "DbSnippetRepository", lambda db: repo)
    monkeypatch.setattr(
        rhyme_suggest_service, "default_dictionary", lambda d, w, r: FakeDictionary(d, w, r, words=PREFIX_WORDS)
    )
    monkeypatch.setattr(rhyme_pattern_service, "DbPatternRepository", lambda db: repo)
    monkeypatch.setattr(
        rhyme_pattern_service, "default_dictionary_index", lambda d, r: fake_dictionary_index(d, r, PREFIX_WORDS)
    )
    monkeypatch.setattr(
        rhyme_pattern_service, "default_dictionary_prefix", lambda d, r: fake_dictionary_prefix(d, r, PREFIX_WORDS)
    )
    import app.api.nlp as nlp_api

    monkeypatch.setattr(nlp_api, "DbSnippetEmbeddingStore", lambda db: FakeStore())
    bank = [_bank_word(w) for w in BANK]

    async def filtered_words(db, owner, tag_filter):
        if tag_filter is not None:
            return [w for w in bank if w.text.startswith("rain")]
        return bank

    async def get_word(db, owner, word_id):
        return next(w for w in bank if w.id == word_id)

    monkeypatch.setattr(bank_service, "filtered_words", filtered_words)
    monkeypatch.setattr(bank_service, "get_word", get_word)

    async def fake_db():
        yield object()

    meaning, _ = meaning_service()
    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=USER)
    app.dependency_overrides[get_meaning_service] = lambda: meaning
    test_client = TestClient(app)
    test_client.bank = bank  # type: ignore[attr-defined]
    yield test_client
    app.dependency_overrides.clear()
