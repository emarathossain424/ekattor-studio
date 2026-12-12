"""
test_images.py — checks the image maker (card #12) and, from card #13, the text drawer.

Run:  .venv/bin/pytest tests/test_images.py -v

conftest.py sets IMAGE_ENGINE="fake" for every test, so nothing costs money.
The tests for the real engine replace openrouter.make_image with a small fake.
"""
import pytest
from PIL import Image

from app.config import settings
from app.services import image_maker, openrouter, text_drawer
from app.services.director_shapes import TextItem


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


# --- Card #13: the text drawer --------------------------------------------------
# Bangla needs "shaping" (Pillow's raqm), or joined letters break. On this Mac
# that needs:  DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib   (see the task-13 note).

def non_transparent_rows(layer):
    """A small helper: the row numbers (y) where the layer has something drawn."""
    rows = []
    for y in range(layer.height):
        for x in range(0, layer.width, 8):                 # every 8th pixel is enough
            if layer.getpixel((x, y))[3] > 0:              # [3] = alpha: 0 = see-through
                rows.append(y)
                break
    return rows


def test_bangla_shaping_works_on_this_computer():
    assert text_drawer.bangla_shaping_works(), (
        "Bangla shaping (raqm) is not available. Run tests with "
        "DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib (see docs/learning/task-13-text-drawer.md)")


def test_is_bangla():
    assert text_drawer.is_bangla("ঈদ অফার") is True
    assert text_drawer.is_bangla("৳1200") is True          # ৳ is in the Bangla block
    assert text_drawer.is_bangla("Eid offer 30%") is False


def test_draw_bangla_text(tmp_path):
    picture_path = make_photo(tmp_path / "picture.png", colour="white", size=(448, 768))
    texts = [TextItem(text="৳1200", place="top", size=56),
             TextItem(text="ঈদ অফার", place="bottom", size=56)]

    out_path = text_drawer.draw_texts(picture_path, texts, tmp_path / "with_text.png")

    result = Image.open(out_path)
    assert result.size == (448, 768)
    assert result.getpixel((224, 40)) != (255, 255, 255)        # something drawn at the top
    assert result.getpixel((224, 650)) != (255, 255, 255)       # and at the bottom


def test_english_text(tmp_path):
    picture_path = make_photo(tmp_path / "picture.png", colour="white", size=(448, 768))
    text_drawer.draw_texts(picture_path, [TextItem(text="Rose Attar", place="center", size=48)],
                           tmp_path / "out.png")
    assert Image.open(tmp_path / "out.png").getpixel((224, 384)) != (255, 255, 255)


def test_text_layer_is_see_through_away_from_the_text():
    layer = text_drawer.text_layer("Eid offer", place="bottom", size=48, width=448, height=768)
    assert layer.mode == "RGBA"
    assert layer.getpixel((5, 5))[3] == 0                       # the top corner is see-through


def test_top_text_is_near_the_top_and_bottom_text_near_the_bottom():
    top = non_transparent_rows(text_drawer.text_layer("Eid", place="top", size=48, width=448, height=768))
    bottom = non_transparent_rows(text_drawer.text_layer("Eid", place="bottom", size=48, width=448, height=768))
    assert sum(top) / len(top) < 768 / 3                       # the middle of the drawing is high
    assert sum(bottom) / len(bottom) > 768 * 2 / 3             # the middle of the drawing is low


def test_long_text_is_made_smaller_to_fit():
    text = "Royal Oud Attar alcohol free long lasting"
    assert text_drawer.fit_font_size(text, size=80, width=448) < 80


def test_bangla_without_shaping_gives_a_clear_error(monkeypatch):
    """Never draw broken Bangla quietly. Stop with a message that says how to fix it."""
    def shaping_is_missing():
        return False

    monkeypatch.setattr(text_drawer, "bangla_shaping_works", shaping_is_missing)
    with pytest.raises(text_drawer.TextDrawError) as error:
        text_drawer.text_layer("ঈদ অফার", place="bottom", size=48, width=448, height=768)
    assert "DYLD_FALLBACK_LIBRARY_PATH" in str(error.value)
