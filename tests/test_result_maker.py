"""
test_result_maker.py — checks the preview maker (card #20) and, later, the result makers (#21, #22).

Run:  .venv/bin/pytest tests/test_result_maker.py -v

conftest.py makes every test use the fake director and fake image maker,
an empty test database and a temporary storage folder. Nothing costs money.
"""
import json
import subprocess
from pathlib import Path

import pytest
from PIL import Image
from sqlmodel import select

from app.db import new_session
from app.models import File, Order, VersionFile
from app.services import fake_ai, files, image_maker, result_maker, video_engines
from app.services.video_engines.base import VideoError
from app.services.video_engines.demo import DemoEngine


def make_video_order_with_photos(session, photo_count=2, place="reel"):
    """A small helper: a saved Standard 10 s video order, with her photos saved as files."""
    order = Order(output_type="video", quality="standard", length_seconds=10,
                  category="perfume", place=place, product_name="Rose Attar")
    session.add(order)
    session.commit()

    folder = files.order_dir(order.id)
    for number in range(1, photo_count + 1):
        path = folder / f"photo_{number}.png"
        Image.new("RGB", (300, 500), "orange").save(path)
        files.add_file(session, order.id, "photo", path)
    return order


def rows_of_kind(session, order_id, kind):
    """A small helper: all files of one kind for this order, oldest first."""
    query = select(File).where(File.order_id == order_id).where(File.kind == kind).order_by(File.id)
    return session.exec(query).all()


# --- Card #20: the preview ------------------------------------------------------

def test_preview_makes_upgraded_photos_and_a_preview_image():
    with new_session() as session:
        order = make_video_order_with_photos(session, photo_count=2)

        preview = result_maker.make_preview(session, order, changes=None)

        upgraded = rows_of_kind(session, order.id, "upgraded_photo")
        photos = rows_of_kind(session, order.id, "photo")
        assert len(upgraded) == 2
        assert upgraded[0].source_id == photos[0].id          # each upgrade points to its photo
        assert upgraded[1].source_id == photos[1].id
        assert preview.kind == "preview_image"
        for row in upgraded + [preview]:
            assert Path(row.path).exists()


def test_preview_saves_the_plan_on_the_order():
    with new_session() as session:
        order = make_video_order_with_photos(session)
        result_maker.make_preview(session, order, changes=None)

        session.refresh(order)
        assert order.plan is not None
        assert len(order.plan["pictures"]) == 3               # Standard 10 s → 3 scenes (fake director)


def test_preview_upgrades_each_photo_once():
    """A plan change makes a NEW preview, but does NOT upgrade her photos again (they are reused)."""
    with new_session() as session:
        order = make_video_order_with_photos(session, photo_count=2)
        result_maker.make_preview(session, order, changes=None)
        result_maker.make_preview(session, order, changes="use roses instead")

        assert len(rows_of_kind(session, order.id, "upgraded_photo")) == 2     # still 2
        assert len(rows_of_kind(session, order.id, "preview_image")) == 2      # a new preview


def test_a_change_goes_into_the_plan_and_the_preview():
    with new_session() as session:
        order = make_video_order_with_photos(session)
        result_maker.make_preview(session, order, changes=None)
        preview = result_maker.make_preview(session, order, changes="use roses instead")

        session.refresh(order)
        assert "use roses instead" in order.plan["plan_text"]
        assert preview.note == "use roses instead"


def test_preview_has_the_shape_of_her_place():
    with new_session() as session:
        order = make_video_order_with_photos(session, place="reel")
        preview = result_maker.make_preview(session, order, changes=None)
        width, height = Image.open(preview.path).size
        assert height > width                                  # Reel → tall (9:16)


def test_costs_are_added_to_the_order(monkeypatch):
    """Every real cost is added to order.real_cost_usd. A reused file costs nothing."""
    def upgrade_for_one_cent(photo, out_path):
        Image.open(photo).save(out_path)
        return 0.01

    def preview_for_two_cents(prompt, references, out_path, aspect_ratio="9:16"):
        Image.new("RGB", (8, 8), "gold").save(out_path)
        return 0.02

    monkeypatch.setattr(image_maker, "upgrade_photo", upgrade_for_one_cent)
    monkeypatch.setattr(image_maker, "make_image", preview_for_two_cents)

    with new_session() as session:
        order = make_video_order_with_photos(session, photo_count=2)
        result_maker.make_preview(session, order, changes=None)
        assert round(order.real_cost_usd, 4) == 0.04          # 2 upgrades + 1 preview

        result_maker.make_preview(session, order, changes="gold cap")
        assert round(order.real_cost_usd, 4) == 0.06          # only 1 new preview; upgrades reused


def test_preview_uses_her_original_when_asked(monkeypatch):
    """If she tapped "Use my original", the new preview is made from her photo, not the upgrade."""
    seen = {}

    def remember_references(prompt, references, out_path, aspect_ratio="9:16"):
        seen["references"] = references
        Image.new("RGB", (8, 8), "gold").save(out_path)
        return 0

    with new_session() as session:
        order = make_video_order_with_photos(session, photo_count=1)
        result_maker.make_preview(session, order, changes=None)

        upgraded = rows_of_kind(session, order.id, "upgraded_photo")[0]
        upgraded.use_original = True
        session.add(upgraded)
        session.commit()

        monkeypatch.setattr(image_maker, "make_image", remember_references)
        result_maker.make_preview(session, order, changes="warmer light")

    assert [path.name for path in seen["references"]] == ["photo_1.png"]


def test_preview_is_only_for_videos():
    with new_session() as session:
        order = Order(output_type="image", category="perfume", place="facebook_post")
        session.add(order)
        session.commit()
        with pytest.raises(ValueError):
            result_maker.make_preview(session, order, changes=None)


def test_aspect_for_each_place():
    assert result_maker.aspect_for("reel") == "9:16"
    assert result_maker.aspect_for("story") == "9:16"
    assert result_maker.aspect_for("facebook_post") == "1:1"
    assert result_maker.aspect_for("instagram_post") == "4:5"
    assert result_maker.aspect_for("cover") == "16:9"
    assert result_maker.aspect_for("something_new") == "1:1"   # unknown → square


# --- Card #21: the final image (image and image ad) ---------------------------------

def make_image_order_with_photo(session, output_type="image_ad", place="facebook_post"):
    """A small helper: a saved image order with her photo and a plan (no plan screen for images)."""
    order = Order(output_type=output_type, category="perfume", place=place, product_name="Rose Attar")
    session.add(order)
    session.commit()

    path = files.order_dir(order.id) / "photo_1.png"
    Image.new("RGB", (600, 600), "white").save(path)
    files.add_file(session, order.id, "photo", path)

    plan, cost = fake_ai.write_plan(order, photos=[path])
    order.plan = plan.model_dump()
    session.add(order)
    session.commit()
    return order


def version_file_ids(session, order_id, version):
    """A small helper: the file ids linked to one version."""
    query = select(VersionFile).where(VersionFile.order_id == order_id).where(VersionFile.version == version)
    ids = []
    for row in session.exec(query).all():
        ids.append(row.file_id)
    return sorted(ids)


def test_image_ad_result_is_png_version_1():
    with new_session() as session:
        order = make_image_order_with_photo(session, "image_ad")

        version = result_maker.make_result(session, order)

        assert version == 1
        assert order.current_version == 1
        results = rows_of_kind(session, order.id, "result")
        assert len(results) == 1
        result_picture = Image.open(results[0].path)
        assert result_picture.format == "PNG"
        assert result_picture.size == (768, 768)              # Facebook post → square
        # The text (product name) is drawn at the bottom: dark band, not the white photo.
        assert result_picture.convert("RGB").getpixel((384, 660)) != (255, 255, 255)


def test_plain_image_has_no_text():
    with new_session() as session:
        order = make_image_order_with_photo(session, "image")
        result_maker.make_result(session, order)
        result = rows_of_kind(session, order.id, "result")[0]
        picture = rows_of_kind(session, order.id, "scene_image")[0]
        assert Image.open(result.path).tobytes() == Image.open(picture.path).tobytes()   # the same picture


def test_each_version_links_its_files():
    with new_session() as session:
        order = make_image_order_with_photo(session)
        result_maker.make_result(session, order)
        picture = rows_of_kind(session, order.id, "scene_image")[0]
        result = rows_of_kind(session, order.id, "result")[0]
        assert version_file_ids(session, order.id, 1) == sorted([picture.id, result.id])


def test_text_only_change_reuses_the_picture(monkeypatch):
    """ "Make the price bigger": version 2 has new text, but the SAME AI picture. No AI cost."""
    calls = []

    def counting_make_image(prompt, references, out_path, aspect_ratio="9:16"):
        calls.append(prompt)
        Image.new("RGB", (768, 768), "white").save(out_path)
        return 0.034

    monkeypatch.setattr(image_maker, "make_image", counting_make_image)

    with new_session() as session:
        order = make_image_order_with_photo(session, "image_ad")
        result_maker.make_result(session, order)
        cost_after_version_1 = order.real_cost_usd

        new_plan, cost = fake_ai.apply_changes(order, result_maker.Plan.model_validate(order.plan),
                                               "make the price bigger", photos=[])
        order.plan = new_plan.model_dump()
        version = result_maker.make_result(session, order)

        assert version == 2
        assert len(calls) == 1                                 # the picture was made only once
        assert order.real_cost_usd == cost_after_version_1     # version 2 cost nothing
        picture = rows_of_kind(session, order.id, "scene_image")[0]
        assert picture.id in version_file_ids(session, order.id, 1)
        assert picture.id in version_file_ids(session, order.id, 2)
        assert len(rows_of_kind(session, order.id, "result")) == 2    # but 2 different results


def test_prompt_change_makes_a_new_picture():
    with new_session() as session:
        order = make_image_order_with_photo(session, "image")
        result_maker.make_result(session, order)

        new_plan, cost = fake_ai.apply_changes(order, result_maker.Plan.model_validate(order.plan),
                                               "use roses instead", photos=[])
        order.plan = new_plan.model_dump()
        result_maker.make_result(session, order)

        assert len(rows_of_kind(session, order.id, "scene_image")) == 2


def test_result_needs_a_plan():
    with new_session() as session:
        order = Order(output_type="image", category="perfume", place="facebook_post")
        session.add(order)
        session.commit()
        with pytest.raises(ValueError):
            result_maker.make_result(session, order)


# --- Card #22: the final video (Standard and Pro) -----------------------------------
# These tests use the fake director, the fake image maker and the DEMO video engine
# (real FFmpeg, free, about 1 second per shot).

def video_seconds_and_audio(path):
    """A small helper: (seconds, has sound) of a video, from ffprobe."""
    command = ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
               "-of", "json", str(path)]
    data = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
    kinds = []
    for stream in data["streams"]:
        kinds.append(stream["codec_type"])
    return float(data["format"]["duration"]), "audio" in kinds


def approved_video_order(session, quality="standard", length_seconds=10, output_type="video"):
    """A small helper: a video order whose preview she already said "yes" to."""
    order = make_video_order_with_photos(session, photo_count=1)
    order.quality = quality
    order.length_seconds = length_seconds
    order.output_type = output_type
    session.add(order)
    session.commit()

    preview = result_maker.make_preview(session, order, changes=None)
    preview.approved = True
    session.add(preview)
    session.commit()
    return order


def test_video_standard_result_is_mp4():
    with new_session() as session:
        order = approved_video_order(session, "standard", 10)

        version = result_maker.make_result(session, order)

        assert version == 1
        result = rows_of_kind(session, order.id, "result")[0]
        assert result.path.endswith(".mp4")
        seconds, has_sound = video_seconds_and_audio(result.path)
        assert abs(seconds - 10) < 0.2                          # exactly what she paid for
        assert has_sound is True                                # music
        assert len(rows_of_kind(session, order.id, "scene_image")) == 3   # Standard 10 s → 3 scenes


@pytest.fixture
def distinct_pictures(monkeypatch):
    """The fake image maker copies her photo, so all its pictures look the same.
    This makes every AI picture a different colour, so 2 shots really are 2 different shots."""
    colours = ["red", "green", "blue", "yellow", "purple", "orange", "pink", "brown"]
    calls = []

    def coloured_picture(prompt, references, out_path, aspect_ratio="9:16"):
        colour = colours[len(calls) % len(colours)]
        calls.append(prompt)
        Image.new("RGB", (448, 768), colour).save(out_path)
        return 0

    monkeypatch.setattr(image_maker, "make_image", coloured_picture)


def test_two_identical_parts_are_linked_once():
    """2 shots made exactly the same way are 1 reused file. The version links it only once."""
    with new_session() as session:
        order = approved_video_order(session, "pro", 10)          # the fake pictures all look the same
        result_maker.make_result(session, order)                  # must not fail on a double link
        assert len(rows_of_kind(session, order.id, "shot")) == 1  # the 2nd shot reused the 1st


def test_video_pro_result_is_exactly_the_paid_length(distinct_pictures):
    with new_session() as session:
        order = approved_video_order(session, "pro", 10)
        result_maker.make_result(session, order)
        result = rows_of_kind(session, order.id, "result")[0]
        seconds, has_sound = video_seconds_and_audio(result.path)
        assert abs(seconds - 10) < 0.2                          # 2 shots × 5 s, no fade lost
        assert len(rows_of_kind(session, order.id, "shot")) == 2
        assert len(rows_of_kind(session, order.id, "start_image")) == 2


def test_video_uses_the_approved_preview_first(monkeypatch):
    seen = []

    def remember(prompt, references, out_path, aspect_ratio="9:16"):
        seen.append(references)
        Image.new("RGB", (448, 768), "gold").save(out_path)
        return 0

    with new_session() as session:
        order = approved_video_order(session, "standard", 5)
        monkeypatch.setattr(image_maker, "make_image", remember)
        result_maker.make_result(session, order)

    for references in seen:
        assert references[0].name == "preview_1.png"            # every scene looks at the preview first


def test_price_edit_reuses_pictures(monkeypatch):
    """A video ad, then "make the price bigger": no new AI pictures, the same scene files."""
    calls = []
    real_make_image = image_maker.make_image

    def counting_make_image(prompt, references, out_path, aspect_ratio="9:16"):
        calls.append(prompt)
        return real_make_image(prompt, references, out_path, aspect_ratio)

    with new_session() as session:
        order = approved_video_order(session, "standard", 5, output_type="video_ad")
        monkeypatch.setattr(image_maker, "make_image", counting_make_image)
        result_maker.make_result(session, order)
        calls_after_version_1 = len(calls)

        new_plan, cost = fake_ai.apply_changes(order, result_maker.Plan.model_validate(order.plan),
                                               "make the price bigger", photos=[])
        order.plan = new_plan.model_dump()
        result_maker.make_result(session, order)

        assert len(calls) == calls_after_version_1               # no new AI picture
        scenes = rows_of_kind(session, order.id, "scene_image")
        assert len(scenes) == 2                                  # Standard 5 s → 2 scenes, made once
        for scene in scenes:
            assert scene.id in version_file_ids(session, order.id, 1)
            assert scene.id in version_file_ids(session, order.id, 2)


class FailsOnceOnShot2:
    """A video engine that fails the FIRST time it makes shot 2, like a crash in the middle."""

    def __init__(self):
        self.made = []                    # the prompt of every shot it really made
        self.failed_once = False

    def make_shot(self, start_image, prompt, seconds, seed, out_path, report):
        if len(self.made) == 1 and not self.failed_once:
            self.failed_once = True
            raise VideoError("The AI video failed in the video maker. Please try again.")
        self.made.append(start_image.name)
        return DemoEngine().make_shot(start_image, prompt, seconds, seed, out_path, report)


def test_retry_after_failure_reuses_finished_parts(monkeypatch, distinct_pictures):
    engine = FailsOnceOnShot2()

    def use_the_failing_engine(name):
        return engine

    monkeypatch.setattr(video_engines, "get_engine", use_the_failing_engine)

    with new_session() as session:
        order = approved_video_order(session, "pro", 10)

        with pytest.raises(VideoError):
            result_maker.make_result(session, order)            # shot 2 fails
        assert order.current_version == 0                       # no version was made

        result_maker.make_result(session, order)                # "Try again"

    assert len(engine.made) == 2                                # shot 1 once, shot 2 once: shot 1 NOT made again


def test_use_original_photo_is_used_in_the_result(monkeypatch):
    """She tapped "Use my original": the scenes look at her photo, not the upgraded copy."""
    seen = []

    def remember(prompt, references, out_path, aspect_ratio="9:16"):
        seen.append(references)
        Image.new("RGB", (448, 768), "gold").save(out_path)
        return 0

    with new_session() as session:
        order = approved_video_order(session, "standard", 5)
        upgraded = rows_of_kind(session, order.id, "upgraded_photo")[0]
        upgraded.use_original = True
        session.add(upgraded)
        session.commit()

        monkeypatch.setattr(image_maker, "make_image", remember)
        result_maker.make_result(session, order)

    names = [path.name for path in seen[0]]
    assert names == ["preview_1.png", "photo_1.png"]


class RemembersPrompts:
    """A video engine that remembers the prompt of every shot (card #35)."""

    def __init__(self):
        self.prompts = []

    def make_shot(self, start_image, prompt, seconds, seed, out_path, report):
        self.prompts.append(prompt)
        return DemoEngine().make_shot(start_image, prompt, seconds, seed, out_path, report)


def test_every_shot_prompt_says_the_product_stays_still(monkeypatch, distinct_pictures):
    """Card #35: the first real Pro video showed a hand lifting the cap. Every shot prompt
    now ends with a fixed sentence: the product stands alone and only the camera and light move."""
    engine = RemembersPrompts()

    def use_this_engine(name):
        return engine

    monkeypatch.setattr(video_engines, "get_engine", use_this_engine)

    with new_session() as session:
        order = approved_video_order(session, "pro", 10)
        result_maker.make_result(session, order)

    assert len(engine.prompts) == 2                             # Pro 10 s → 2 shots
    for prompt in engine.prompts:
        assert prompt.endswith(result_maker.STILL_PRODUCT)
        assert prompt.startswith("Slow push in")                # the director's words come first
