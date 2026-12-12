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


# --- Card #34: one model setting per job (decision D74) ---------------------

def test_model_settings_exist():
    """Every AI model is a setting. The defaults are the cheap TEST models.
    _env_file=None means: ignore your .env file, show only the defaults."""
    fresh = Settings(_env_file=None)
    assert fresh.DIRECTOR_MODEL == "google/gemini-3.1-flash-lite"
    assert fresh.IMAGE_MODEL == "black-forest-labs/flux-3-image-klein"
    assert fresh.IMAGE_API == "images"
    assert fresh.UPGRADE_MODEL == ""          # empty = use the image model
    assert fresh.UPGRADE_API == ""
    assert fresh.VIDEO_MODEL == ""            # for a future OpenRouter video engine
    assert fresh.COMFYUI_WORKFLOW == "ltx_image_to_video.json"


def test_upgrade_falls_back_to_image_model():
    """If UPGRADE_MODEL is empty, the photo upgrade uses the image model and its API."""
    fresh = Settings(_env_file=None, IMAGE_MODEL="model-a", IMAGE_API="chat")
    assert fresh.upgrade_model() == "model-a"
    assert fresh.upgrade_api() == "chat"


def test_upgrade_can_use_its_own_model():
    """If UPGRADE_MODEL is set, the photo upgrade uses it instead."""
    fresh = Settings(_env_file=None, IMAGE_MODEL="model-a", IMAGE_API="chat",
                     UPGRADE_MODEL="model-b", UPGRADE_API="images")
    assert fresh.upgrade_model() == "model-b"
    assert fresh.upgrade_api() == "images"


def test_env_changes_the_model(monkeypatch):
    """Changing a model needs no code change: only the environment (or .env)."""
    monkeypatch.setenv("IMAGE_MODEL", "google/gemini-3.1-flash-lite-image")
    monkeypatch.setenv("IMAGE_API", "chat")
    fresh = Settings(_env_file=None)
    assert fresh.IMAGE_MODEL == "google/gemini-3.1-flash-lite-image"
    assert fresh.IMAGE_API == "chat"


def test_wrong_image_api_is_refused():
    """IMAGE_API can only be "images" or "chat". A typo stops the app at once."""
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(_env_file=None, IMAGE_API="image")
