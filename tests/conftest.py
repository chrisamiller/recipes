import os
import tempfile

# Before the app is imported: a throwaway data folder, never the real one.
os.environ.update(RECIPES_DATA_DIR=tempfile.mkdtemp(prefix="recipes-test-"), RECIPES_STORE="local", RECIPES_AUTH="off")

import pytest
from fastapi.testclient import TestClient

from app import auth, main, store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "db", store.LocalStore(tmp_path))
    auth._failures.clear()
    return TestClient(main.app, base_url="https://testserver", follow_redirects=False)


@pytest.fixture
def locked(client, monkeypatch):
    """The same app with sign-in turned on."""
    monkeypatch.setenv("RECIPES_AUTH", "on")
    monkeypatch.setenv("RECIPES_PASSWORD", "open sesame")
    monkeypatch.setenv("RECIPES_SECRET_KEY", "k" * 32)
    monkeypatch.setenv("RECIPES_API_TOKEN", "tok-123")
    return client
