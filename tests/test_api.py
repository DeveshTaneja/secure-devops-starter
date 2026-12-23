import uuid

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture(autouse=True)
def clear_notes():
    main._notes.clear()
    yield
    main._notes.clear()


client = TestClient(main.app)


def test_health_and_ready():
    assert client.get("/healthz").json() == {"status": "ok"}
    body = client.get("/readyz").json()
    assert body["status"] == "ready"


def test_security_headers_present():
    r = client.get("/healthz")
    for header in main.SECURITY_HEADERS:
        assert header in r.headers
    assert "server" not in r.headers


def test_create_list_get_delete_note():
    r = client.post("/api/v1/notes", json={"title": "hello", "body": "world"})
    assert r.status_code == 201
    note_id = r.json()["id"]

    assert [n["id"] for n in client.get("/api/v1/notes").json()] == [note_id]
    assert client.get(f"/api/v1/notes/{note_id}").json()["title"] == "hello"

    assert client.delete(f"/api/v1/notes/{note_id}").status_code == 204
    assert client.get(f"/api/v1/notes/{note_id}").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},                       # empty title
        {"title": "x" * 121},                # title too long
        {"title": "ok", "body": "x" * 5001}, # body too long
        {"body": "missing title"},
    ],
)
def test_input_validation_rejects_bad_payloads(payload):
    assert client.post("/api/v1/notes", json=payload).status_code == 422


def test_non_uuid_id_is_rejected():
    assert client.get("/api/v1/notes/../../etc/passwd").status_code in (404, 422)
    assert client.get("/api/v1/notes/not-a-uuid").status_code == 422


def test_unknown_note_returns_404():
    assert client.get(f"/api/v1/notes/{uuid.uuid4()}").status_code == 404


def test_note_limit(monkeypatch):
    monkeypatch.setattr(main, "MAX_NOTES", 2)
    for i in range(2):
        assert client.post("/api/v1/notes", json={"title": f"n{i}"}).status_code == 201
    assert client.post("/api/v1/notes", json={"title": "one too many"}).status_code == 507
