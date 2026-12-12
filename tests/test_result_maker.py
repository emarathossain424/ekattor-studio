"""
test_result_maker.py — checks the preview maker (card #20) and, later, the result makers (#21, #22).

Run:  .venv/bin/pytest tests/test_result_maker.py -v

conftest.py makes every test use the fake director and fake image maker,
an empty test database and a temporary storage folder. Nothing costs money.
"""
from pathlib import Path

import pytest
from PIL import Image
from sqlmodel import select

from app.db import new_session
from app.models import File, Order
from app.services import files, image_maker, result_maker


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
