"""
test_config.py — checks the settings in app/config.py.

Run:  .venv/bin/pytest tests/test_config.py -v
"""
from app.config import Settings, settings


def test_defaults_are_fake_and_free():
    """With no .env file, nothing costs money: fake AI and the demo video engine."""
    assert settings.DIRECTOR_ENGINE == "fake"
    assert settings.IMAGE_ENGINE == "fake"
    assert settings.VIDEO_ENGINE == "demo"
    assert settings.CREDIT_VALUE_USD == 0.008
    # The LTX video model needs sizes that are multiples of 32.
    assert settings.VIDEO_WIDTH % 32 == 0
    assert settings.VIDEO_HEIGHT % 32 == 0


def test_video_is_tall_9_by_16():
    """Facebook Reels are tall: height is bigger than width."""
    assert settings.VIDEO_HEIGHT > settings.VIDEO_WIDTH


def test_environment_variable_wins(monkeypatch):
    """A value from the environment (or .env) replaces the default."""
    monkeypatch.setenv("VIDEO_ENGINE", "comfyui")
    monkeypatch.setenv("CREDIT_MARGIN", "2.5")
    fresh = Settings()                      # read the settings again
    assert fresh.VIDEO_ENGINE == "comfyui"
    assert fresh.CREDIT_MARGIN == 2.5       # text "2.5" became the number 2.5


def test_env_file_is_read(tmp_path):
    """Values written in a .env file are used. Here we use a test .env file, not the real one."""
    env_file = tmp_path / ".env"
    env_file.write_text('IMAGE_ENGINE=openrouter\nFRONTEND_ORIGINS=["http://a.test", "http://b.test"]\n')
    fresh = Settings(_env_file=env_file)
    assert fresh.IMAGE_ENGINE == "openrouter"
    assert fresh.FRONTEND_ORIGINS == ["http://a.test", "http://b.test"]   # JSON text became a list


def test_tests_use_a_temporary_storage_folder(tmp_path):
    """conftest.py moves storage into a temp folder, so tests never touch real files."""
    assert str(settings.STORAGE_DIR).startswith(str(tmp_path))
