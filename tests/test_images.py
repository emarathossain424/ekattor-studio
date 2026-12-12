"""
test_images.py — checks the image maker (card #12) and, from card #13, the text drawer.

Run:  .venv/bin/pytest tests/test_images.py -v

conftest.py sets IMAGE_ENGINE="fake" for every test, so nothing costs money.
The tests for the real engine replace openrouter.make_image with a small fake.
"""
import pytest
from PIL import Image

from app.config import settings
from app.services import image_maker, openrouter


def make_photo(path, colour="red", size=(300, 500)):
    """A small helper: save a plain coloured photo, like her product photo."""
    Image.new("RGB", size, colour).save(path)
    return path


# --- Fake engine (the default in tests) --------------------------------------

def test_fake_image_has_video_size(tmp_path):
    photo = make_photo(tmp_path / "photo.jpg")
    out_path = tmp_path / "preview.png"

    cost = image_maker.make_image("any prompt", [photo], out_path, aspect_ratio="9:16")

    picture = Image.open(out_path)
    assert picture.size == (settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT)    # 448 x 768
    assert picture.format == "PNG"
    assert cost == 0


def test_fake_square_image(tmp_path):
    photo = make_photo(tmp_path / "photo.png")
    image_maker.make_image("any prompt", [photo], tmp_path / "post.png", aspect_ratio="1:1")
    width, height = Image.open(tmp_path / "post.png").size
    assert width == height


def test_fake_image_keeps_the_photo_colour(tmp_path):
    """The fake makes the picture from her photo, so a red photo gives a red picture."""
    photo = make_photo(tmp_path / "photo.png", colour="red")
    image_maker.make_image("any prompt", [photo], tmp_path / "out.png")
    middle_pixel = Image.open(tmp_path / "out.png").getpixel((100, 100))
    assert middle_pixel == (255, 0, 0)


def test_fake_image_without_photo_is_grey(tmp_path):
    image_maker.make_image("any prompt", [], tmp_path / "out.png")
    assert Image.open(tmp_path / "out.png").getpixel((10, 10)) == (200, 200, 200)


def test_fake_upgrade_turns_a_jpeg_into_png(tmp_path):
    photo = make_photo(tmp_path / "photo.jpg")
    image_maker.upgrade_photo(photo, tmp_path / "upgraded.png")
    assert Image.open(tmp_path / "upgraded.png").format == "PNG"


def test_unknown_shape_uses_tall_video_size(tmp_path):
    image_maker.make_image("any prompt", [], tmp_path / "out.png", aspect_ratio="3:7")
    assert Image.open(tmp_path / "out.png").size == (settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT)


def test_fake_upgrade_copies_the_photo(tmp_path):
    """The fake upgrade changes nothing: same size, same colour, saved as PNG."""
    # PNG keeps exact colours. (JPEG changes them a little: blue can become (0, 0, 254).)
    photo = make_photo(tmp_path / "photo.png", colour="blue", size=(320, 240))
    out_path = tmp_path / "upgraded_1.png"

    cost = image_maker.upgrade_photo(photo, out_path)

    upgraded = Image.open(out_path)
    assert upgraded.size == (320, 240)
    assert upgraded.getpixel((5, 5)) == (0, 0, 255)
    assert upgraded.format == "PNG"
    assert cost == 0


# --- Real engine, with a FAKE openrouter.make_image ---------------------------

class FakeImageService:
    """A fake OpenRouter for pictures. It remembers every call and saves a tiny PNG."""

    def __init__(self):
        self.calls = []

    def make_image(self, model, api, prompt, references, out_path, aspect_ratio=None, client=None):
        self.calls.append({"model": model, "api": api, "prompt": prompt,
                           "references": references, "aspect_ratio": aspect_ratio})
        Image.new("RGB", (8, 8), "green").save(out_path)
        return 0.014


def use_fake_image_service(monkeypatch):
    monkeypatch.setattr(settings, "IMAGE_ENGINE", "openrouter")
    fake = FakeImageService()
    monkeypatch.setattr(openrouter, "make_image", fake.make_image)
    return fake


def test_real_engine_uses_the_image_model_settings(monkeypatch, tmp_path):
    fake = use_fake_image_service(monkeypatch)
    monkeypatch.setattr(settings, "IMAGE_MODEL", "google/gemini-3.1-flash-lite-image")
    monkeypatch.setattr(settings, "IMAGE_API", "chat")
    photo = make_photo(tmp_path / "photo.png")

    cost = image_maker.make_image("Bottle on roses", [photo], tmp_path / "out.png", aspect_ratio="9:16")

    call = fake.calls[0]
    assert call["model"] == "google/gemini-3.1-flash-lite-image"
    assert call["api"] == "chat"
    assert call["prompt"] == "Bottle on roses"
    assert call["references"] == [photo]
    assert call["aspect_ratio"] == "9:16"
    assert cost == 0.014


def test_real_upgrade_uses_the_image_model_when_upgrade_model_is_empty(monkeypatch, tmp_path):
    fake = use_fake_image_service(monkeypatch)
    monkeypatch.setattr(settings, "IMAGE_MODEL", "black-forest-labs/flux-3-image-klein")
    monkeypatch.setattr(settings, "IMAGE_API", "images")
    monkeypatch.setattr(settings, "UPGRADE_MODEL", "")
    photo = make_photo(tmp_path / "photo.png")

    image_maker.upgrade_photo(photo, tmp_path / "upgraded.png")

    call = fake.calls[0]
    assert call["model"] == "black-forest-labs/flux-3-image-klein"
    assert call["api"] == "images"
    assert call["references"] == [photo]
    assert "exactly" in call["prompt"]               # the "keep the product the same" rule (D47)


def test_real_upgrade_can_use_its_own_model(monkeypatch, tmp_path):
    fake = use_fake_image_service(monkeypatch)
    monkeypatch.setattr(settings, "UPGRADE_MODEL", "bytedance-seed/seedream-5-5")
    monkeypatch.setattr(settings, "UPGRADE_API", "images")
    image_maker.upgrade_photo(make_photo(tmp_path / "photo.png"), tmp_path / "upgraded.png")
    assert fake.calls[0]["model"] == "bytedance-seed/seedream-5-5"


def test_unknown_engine_is_refused(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "IMAGE_ENGINE", "magic")
    with pytest.raises(ValueError):
        image_maker.make_image("P", [], tmp_path / "out.png")
