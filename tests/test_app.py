"""Basic tests for Q-Pix agent.

Run with:  pip install pytest && pytest
"""
import os
import sys

import pytest

# Ensure the project root is on the path so we can import app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app  # noqa: E402


@pytest.fixture
def client():
    app.app.config["TESTING"] = True
    with app.app.test_client() as client:
        yield client


def test_index_returns_200(client):
    """The web UI should load without auth when auth is disabled."""
    os.environ["QPIX_REQUIRE_AUTH"] = "0"
    resp = client.get("/")
    assert resp.status_code == 200


def test_models_endpoint_returns_list(client):
    """When Ollama is unreachable, /api/models should return an empty list, not crash."""
    os.environ["QPIX_REQUIRE_AUTH"] = "0"
    resp = client.get("/api/models")
    assert resp.status_code == 200
    data = resp.get_json()
    assert isinstance(data, list)


def test_chat_requires_auth_when_enabled():
    """With auth enabled, /api/chat should return 401 without credentials."""
    os.environ["QPIX_REQUIRE_AUTH"] = "1"
    os.environ["QPIX_USERNAME"] = "testuser"
    os.environ["QPIX_PASSWORD"] = "testpass"
    import importlib
    import app as app_module
    importlib.reload(app_module)
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as client:
        resp = client.post(
            "/api/chat",
            json={"messages": [{"role": "user", "content": "hi"}], "model": "qwen3:4b"},
        )
    assert resp.status_code == 401


def test_trunc_respects_limit():
    """_trunc should cut long text at the limit and append a truncation marker."""
    long_text = "x" * 10000
    result = app._trunc(long_text, limit=100)
    assert result.startswith("x" * 100)
    assert result.endswith("\n...[truncated]")
    assert len(result) == 100 + 1 + len("...[truncated]")


def test_device_profile_low():
    """Low profile should use smaller image width and fewer steps."""
    os.environ["QPIX_DEVICE_PROFILE"] = "low"
    # Re-import to re-evaluate module-level config
    import importlib
    importlib.reload(app)
    assert app.IMAGE_WIDTH <= 800
    assert app.MAX_STEPS <= 12
