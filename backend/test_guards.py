from fastapi.testclient import TestClient
import numpy
import pytest

import api
import catalogue
import llm
import worker
from test_api import workbook
from test_catalogue import EXT


@pytest.fixture
def guard_client(conn, monkeypatch):
    """TestClient wired to the isolated test Postgres schema without background threads."""
    monkeypatch.setattr(worker, "start", lambda: None)
    with TestClient(api.create_app()) as c:
        yield c


@pytest.mark.parametrize(
    "api_key",
    ["", "paste_your_google_ai_studio_api_key_here"],
)
def test_health_ok_and_upload_503_without_google_key(guard_client, monkeypatch, api_key):
    monkeypatch.setattr(llm, "CHAT_PROVIDER", "google")
    monkeypatch.setattr(llm, "EMBED_PROVIDER", "google")
    monkeypatch.setattr(llm, "GEMINI_API_KEY", api_key)

    health = guard_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    res = guard_client.post(
        "/submissions",
        files={"file": ("dummy.xlsx", workbook())},
    )
    assert res.status_code == 503
    body = res.json()
    assert body["code"] == "configuration_error"
    assert "GEMINI_API_KEY" in body["message"]


def test_ollama_mode_does_not_require_google_key(conn, monkeypatch):
    monkeypatch.setattr(llm, "CHAT_PROVIDER", "ollama")
    monkeypatch.setattr(llm, "EMBED_PROVIDER", "ollama")
    monkeypatch.setattr(llm, "GEMINI_API_KEY", "")

    assert api.get_runtime_guard_error(conn) is None


def test_upload_409_when_embedding_model_mismatches(guard_client, conn, monkeypatch):
    monkeypatch.setattr(llm, "CHAT_PROVIDER", "google")
    monkeypatch.setattr(llm, "EMBED_PROVIDER", "google")
    monkeypatch.setattr(llm, "GEMINI_API_KEY", "test-dummy-key")
    monkeypatch.setattr(llm, "EMBED_MODEL", "bge-m3")
    monkeypatch.setattr(
        llm,
        "embed",
        lambda texts: numpy.full((len(texts), llm.EMBED_DIM), 0.5, dtype=numpy.float32),
    )

    catalogue.store_card(conn, EXT, "accepted")

    # Switch configured embedding model to a different one against the existing catalogue
    monkeypatch.setattr(llm, "EMBED_MODEL", "gemini-embedding-001")

    res = guard_client.post(
        "/submissions",
        files={"file": ("dummy.xlsx", workbook())},
    )
    assert res.status_code == 409
    body = res.json()
    assert body["code"] == "embedding_model_mismatch"
    assert "bge-m3" in body["message"]
    assert "gemini-embedding-001" in body["message"]
    assert "docker compose down -v" in body["message"]
