"""A small notes API used to demonstrate a secure container + Kubernetes delivery pipeline.

The application is intentionally simple; the interesting parts of this repository are
the Dockerfile, the Helm chart and the CI pipelines around it.
"""

from __future__ import annotations

import os
import threading
import uuid
from datetime import UTC, datetime

from fastapi import FastAPI, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

APP_ENV = os.getenv("APP_ENV", "dev")
APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
MAX_NOTES = int(os.getenv("MAX_NOTES", "1000"))

# Interactive API docs are handy locally but are an unnecessary information leak in production.
_docs = None if APP_ENV == "prod" else "/docs"

app = FastAPI(title="secure-devops-starter", version=APP_VERSION, docs_url=_docs, redoc_url=None)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cache-Control": "no-store",
}


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    if "server" in response.headers:
        del response.headers["server"]
    return response


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    body: str = Field(default="", max_length=5000)


class Note(NoteIn):
    id: str
    created_at: datetime


_notes: dict[str, Note] = {}
_lock = threading.Lock()


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict[str, str]:
    """Liveness: the process is up."""
    return {"status": "ok"}


@app.get("/readyz", include_in_schema=False)
def readyz() -> dict[str, str]:
    """Readiness: the app can serve traffic."""
    return {"status": "ready", "version": APP_VERSION, "env": APP_ENV}


@app.get("/api/v1/notes", response_model=list[Note])
def list_notes() -> list[Note]:
    with _lock:
        return sorted(_notes.values(), key=lambda n: n.created_at)


@app.post("/api/v1/notes", response_model=Note, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteIn) -> Note:
    with _lock:
        if len(_notes) >= MAX_NOTES:
            raise HTTPException(status_code=status.HTTP_507_INSUFFICIENT_STORAGE, detail="note limit reached")
        note = Note(id=str(uuid.uuid4()), created_at=datetime.now(UTC), **payload.model_dump())
        _notes[note.id] = note
        return note


@app.get("/api/v1/notes/{note_id}", response_model=Note)
def get_note(note_id: uuid.UUID) -> Note:
    with _lock:
        note = _notes.get(str(note_id))
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="note not found")
    return note


@app.delete("/api/v1/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: uuid.UUID) -> Response:
    with _lock:
        if _notes.pop(str(note_id), None) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="note not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
