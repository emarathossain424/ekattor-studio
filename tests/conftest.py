"""
conftest.py — shared setup for ALL tests. pytest reads this file by itself.

The fixture below runs before every test (autouse=True). It makes each test safe:
  - the database is the TEST database (ekattor_test), never your real one,
  - every table is emptied and made again, so each test starts clean,
  - files go into a new temporary folder (tmp_path),
  - the AI engines are always fake, so a test never costs money,
    even if your .env file says "openrouter".
After the test, monkeypatch puts every setting back as it was.
"""
import pytest
from sqlmodel import SQLModel

from app.config import settings
from app.db import create_tables, get_engine


@pytest.fixture(autouse=True)
def test_settings(tmp_path, monkeypatch):
    # Safety check: never empty a database whose name does not end in "_test".
    assert settings.TEST_DATABASE_URL.endswith("_test"), "TEST_DATABASE_URL must end with _test"
    monkeypatch.setattr(settings, "DATABASE_URL", settings.TEST_DATABASE_URL)

    # Start every test with empty tables.
    create_tables()                                  # loads the table classes and makes the tables
    SQLModel.metadata.drop_all(get_engine())         # delete all tables (and their rows)
    create_tables()                                  # make them again, empty

    storage = tmp_path / "storage"
    storage.mkdir()
    monkeypatch.setattr(settings, "STORAGE_DIR", storage)
    monkeypatch.setattr(settings, "DIRECTOR_ENGINE", "fake")
    monkeypatch.setattr(settings, "IMAGE_ENGINE", "fake")
    monkeypatch.setattr(settings, "VIDEO_ENGINE", "demo")
    return settings
