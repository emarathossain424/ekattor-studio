"""
test_files.py — checks the file helpers: save, fingerprint, reuse, reference photos.

Run:  .venv/bin/pytest tests/test_files.py -v

conftest.py gives every test an empty test database and a temporary storage folder.
"""
from pathlib import Path

from PIL import Image

from app.config import settings
from app.db import new_session
from app.models import Order
from app.services import files


def save_order():
    """A small helper: save a new video order and return its id."""
    order = Order(output_type="video", quality="standard", length_seconds=10,
                  category="perfume", place="reel")
    with new_session() as session:
        session.add(order)
        session.commit()
        return order.id


def make_picture(path, colour="red"):
    """A small helper: a tiny real PNG on disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), colour).save(path)
    return path


# --- order_dir and public_url --------------------------------------------------

def test_order_dir_is_made_inside_storage():
    folder = files.order_dir("a1b2c3d4")
    assert folder == settings.STORAGE_DIR / "orders" / "a1b2c3d4"
    assert folder.is_dir()


def test_public_url():
    path = settings.STORAGE_DIR / "orders" / "a1b2c3d4" / "preview_1.png"
    assert files.public_url(path) == "/files/orders/a1b2c3d4/preview_1.png"


# --- fingerprint ---------------------------------------------------------------

def test_fingerprint_same_parts_same_code():
    first = files.fingerprint(["The same bottle on a gold table", 5, "zoom_in"])
    second = files.fingerprint(["The same bottle on a gold table", 5, "zoom_in"])
    assert first == second
    assert len(first) == 16


def test_fingerprint_changes_when_a_part_changes():
    first = files.fingerprint(["The same bottle on a gold table", 5])
    second = files.fingerprint(["The same bottle on roses", 5])
    assert first != second


def test_fingerprint_uses_image_content_not_its_name(tmp_path):
    """Two files with the same picture inside give the same code, even with different names."""
    red_1 = make_picture(tmp_path / "a.png", "red")
    red_2 = make_picture(tmp_path / "b.png", "red")
    assert files.fingerprint(["prompt", red_1]) == files.fingerprint(["prompt", red_2])


def test_fingerprint_changes_when_image_content_changes(tmp_path):
    picture = make_picture(tmp_path / "photo.png", "red")
    before = files.fingerprint(["prompt", picture])
    make_picture(picture, "blue")                        # same name, new picture inside
    after = files.fingerprint(["prompt", picture])
    assert before != after


# --- add_file and find_reusable -----------------------------------------------

def test_add_file_saves_a_row():
    order_id = save_order()
    path = make_picture(files.order_dir(order_id) / "photo_1.png")
    with new_session() as session:
        saved = files.add_file(session, order_id, "photo", path)
        assert saved.id is not None                     # the database gave it a number
        assert saved.path == str(path)


def test_find_reusable_finds_a_file_made_the_same_way():
    order_id = save_order()
    path = make_picture(files.order_dir(order_id) / "scene_1.png")
    code = files.fingerprint(["scene 1 prompt", 3.33, "zoom_in"])

    with new_session() as session:
        files.add_file(session, order_id, "scene_image", path, fingerprint=code, cost_usd=0.014)
        found = files.find_reusable(session, order_id, code)

    assert found is not None
    assert found.path == str(path)


def test_find_reusable_returns_none_for_a_new_code():
    order_id = save_order()
    with new_session() as session:
        assert files.find_reusable(session, order_id, "0000000000000000") is None


def test_find_reusable_ignores_a_file_missing_from_disk():
    """If the file was deleted from disk, it cannot be reused. Make it again."""
    order_id = save_order()
    path = make_picture(files.order_dir(order_id) / "scene_1.png")
    with new_session() as session:
        files.add_file(session, order_id, "scene_image", path, fingerprint="abcdabcdabcdabcd")
    path.unlink()                                       # delete the file
    with new_session() as session:
        assert files.find_reusable(session, order_id, "abcdabcdabcdabcd") is None


def test_find_reusable_only_looks_in_the_same_order():
    first_order = save_order()
    second_order = save_order()
    path = make_picture(files.order_dir(first_order) / "scene_1.png")
    with new_session() as session:
        files.add_file(session, first_order, "scene_image", path, fingerprint="abcdabcdabcdabcd")
        assert files.find_reusable(session, second_order, "abcdabcdabcdabcd") is None


# --- photos_for and reference_images ------------------------------------------

def add_photo_with_upgrade(session, order_id, number, use_original=False):
    """A small helper: her photo, plus its upgraded copy."""
    folder = files.order_dir(order_id)
    photo = files.add_file(session, order_id, "photo", make_picture(folder / f"photo_{number}.png"))
    upgraded = files.add_file(session, order_id, "upgraded_photo",
                              make_picture(folder / f"upgraded_{number}.png"), source_id=photo.id)
    if use_original:
        upgraded.use_original = True
        session.add(upgraded)
        session.commit()
    return photo, upgraded


def test_photos_for_gives_her_photos_first_one_first():
    order_id = save_order()
    with new_session() as session:
        add_photo_with_upgrade(session, order_id, 1)
        add_photo_with_upgrade(session, order_id, 2)
        photos = files.photos_for(session, order_id)
    assert [path.name for path in photos] == ["photo_1.png", "photo_2.png"]


def test_reference_images_put_approved_preview_image_first():
    order_id = save_order()
    with new_session() as session:
        add_photo_with_upgrade(session, order_id, 1)
        preview = files.add_file(session, order_id, "preview_image",
                                 make_picture(files.order_dir(order_id) / "preview_1.png"))
        preview.approved = True
        session.add(preview)
        session.commit()
        order = session.get(Order, order_id)
        references = files.reference_images(session, order)

    assert [path.name for path in references] == ["preview_1.png", "upgraded_1.png"]


def test_reference_images_use_original_when_asked():
    order_id = save_order()
    with new_session() as session:
        add_photo_with_upgrade(session, order_id, 1, use_original=True)
        add_photo_with_upgrade(session, order_id, 2)
        order = session.get(Order, order_id)
        references = files.reference_images(session, order)

    assert [path.name for path in references] == ["photo_1.png", "upgraded_2.png"]


def test_reference_images_skip_a_preview_that_is_not_approved():
    order_id = save_order()
    with new_session() as session:
        add_photo_with_upgrade(session, order_id, 1)
        files.add_file(session, order_id, "preview_image",
                       make_picture(files.order_dir(order_id) / "preview_1.png"))   # not approved
        order = session.get(Order, order_id)
        references = files.reference_images(session, order)
    assert [path.name for path in references] == ["upgraded_1.png"]


def test_reference_images_for_an_image_order_are_her_photos():
    """Image orders have no upgrade and no preview: just her photo."""
    order_id = save_order()
    with new_session() as session:
        files.add_file(session, order_id, "photo", make_picture(files.order_dir(order_id) / "photo_1.png"))
        order = session.get(Order, order_id)
        references = files.reference_images(session, order)
    assert [path.name for path in references] == ["photo_1.png"]
    assert isinstance(references[0], Path)
