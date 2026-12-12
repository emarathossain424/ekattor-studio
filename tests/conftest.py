"""
conftest.py — shared setup for ALL tests. pytest reads this file by itself.

The fixture below runs before every test (autouse=True). It makes each test safe:
  - files and the database go into a new temporary folder (tmp_path),
  - the AI engines are always fake, so a test never costs money,
    even if your .env file says "openrouter".
After the test, monkeypatch puts every setting back as it was.
"""
import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def test_settings(tmp_path, monkeypatch):
    storage = tmp_path / "storage"
    storage.mkdir()

    monkeypatch.setattr(settings, "STORAGE_DIR", storage)
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{storage / 'test.db'}")
    monkeypatch.setattr(settings, "DIRECTOR_ENGINE", "fake")
    monkeypatch.setattr(settings, "IMAGE_ENGINE", "fake")
    monkeypatch.setattr(settings, "VIDEO_ENGINE", "demo")
    return settings
