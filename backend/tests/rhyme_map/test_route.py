"""POST /api/nlp/rhyme-map through the app (fake repository)."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.db.database import get_db
from app.main import app
from app.services import rhyme_pattern_service

from .fakes import map_repo

URL = "/api/nlp/rhyme-map"
RANGE = {"canvas_id": "c1", "snippet_id": "s-verse", "line_start": 0, "line_end": 4}


@pytest.fixture
def client(monkeypatch):
    repo = map_repo()
    monkeypatch.setattr(rhyme_pattern_service, "DbPatternRepository", lambda db: repo)

    async def fake_db():
        yield object()

    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id="u1")
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_shape(client: TestClient):
    res = client.post(URL, json=RANGE)
    assert res.status_code == 200, res.text
    body = res.json()
    assert set(body) == {"lines", "groups", "match", "prefix_mode", "elapsed_ms"}
    assert body["match"] == "rhyme" and body["prefix_mode"] == "sound"
    assert set(body["lines"][0]) == {"line_index", "text", "words", "grid_line"}
    group = body["groups"][0]
    assert set(group) == {"id", "colour", "label", "members", "cohesion", "band", "syllable_count", "lines_covered"}
    member = group["members"][0]
    assert set(member) == {"line_index", "word_start", "word_end", "text", "syllables", "prefix_letters"}
    assert set(member["syllables"][0]) == {"cell_index", "word_index", "syllable_index"}
    assert member["prefix_letters"] is None


def test_prefix_spelling(client: TestClient):
    res = client.post(URL, json={**RANGE, "snippet_id": "s-prefix", "line_end": 2, "match": "prefix", "prefix_mode": "spelling"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["match"] == "prefix" and body["prefix_mode"] == "spelling"
    assert {g["label"] for g in body["groups"]} == {"confide", "conf"}
    assert all(m["prefix_letters"] == len(g["label"]) for g in body["groups"] for m in g["members"])


def test_single_line(client: TestClient):
    res = client.post(URL, json={**RANGE, "snippet_id": "s-internal", "line_end": 1})
    assert res.status_code == 200, res.text
    [group] = res.json()["groups"]
    assert [m["text"] for m in group["members"]] == ["copy", "sloppy,", "top be"]


@pytest.mark.parametrize(
    "over",
    [
        {"line_start": 2, "line_end": 2},
        {"line_start": 0, "line_end": 9},
        {"snippet_id": "s-long", "line_start": 0, "line_end": 17},
        {"snippet_id": "s-gapped", "line_start": 2, "line_end": 3},
    ],
)
def test_range_invalid(client: TestClient, over):
    res = client.post(URL, json={**RANGE, **over})
    assert res.status_code == 422, res.text
    detail = res.json()["detail"]
    assert detail["error"] == "map_range_invalid"
    assert isinstance(detail["message"], str) and detail["message"]


@pytest.mark.parametrize(
    "over",
    [{"canvas_id": "c-other"}, {"snippet_id": "s-elsewhere"}, {"snippet_id": "missing"}],
)
def test_not_found(client: TestClient, over):
    res = client.post(URL, json={**RANGE, **over})
    assert res.status_code == 404, res.text
    assert isinstance(res.json()["detail"], str)


@pytest.mark.parametrize(
    "over",
    [{"min_prefix_letters": 9}, {"min_score": 0.2}, {"match": "suffix"}, {"line_start": -1}, {"canvas_id": ""}],
)
def test_request_validation(client: TestClient, over):
    res = client.post(URL, json={**RANGE, **over})
    assert res.status_code == 422
    assert isinstance(res.json()["detail"], list)


def test_bad_weights_are_422(client: TestClient):
    res = client.post(URL, json={**RANGE, "weights": {"vowel": 0.0, "coda": 0.0, "onset": 1.0}})
    assert res.status_code == 422


def test_requires_auth():
    app.dependency_overrides.clear()
    res = TestClient(app).post(URL, json=RANGE)
    assert res.status_code in (401, 403)
