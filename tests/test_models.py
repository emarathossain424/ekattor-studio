"""
test_models.py — checks that orders are saved in PostgreSQL and loaded back correctly.

Run:  .venv/bin/pytest tests/test_models.py -v

conftest.py gives every test empty tables in the TEST database (ekattor_test).
"""
from app.config import settings
from app.db import get_engine, new_session
import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from app.models import File, Order, VersionFile


def make_order():
    """A small helper: a new order with the fields from the upload screen (D72)."""
    return Order(output_type="video_ad", quality="standard", length_seconds=10,
                 product_name="Royal Attar",
                 description="Alcohol-free attar made with oud and rose. 12 ml, 450 taka.",
                 category="perfume", place="reel")


def test_order_id_is_8_chars():
    order = make_order()
    assert len(order.id) == 8
    assert make_order().id != order.id          # every order gets a new id


def test_new_order_starts_at_asking():
    order = make_order()
    assert order.status == "asking"
    assert order.busy is False
    assert order.progress == 0
    assert order.questions == []
    assert order.answers == {}
    assert order.plan is None


def test_order_saves_and_loads_json_fields():
    order = make_order()
    order.questions = [{"id": "q1", "text": "What is this ad for?", "type": "choice",
                        "options": ["Eid promo", "Discount"]}]
    order.answers = {"q1": "Eid promo"}

    # Save it, then close the session.
    with new_session() as session:
        session.add(order)
        session.commit()
        order_id = order.id

    # Open a NEW session and load it again from the database file.
    with new_session() as session:
        loaded = session.get(Order, order_id)

    assert loaded.questions[0]["options"] == ["Eid promo", "Discount"]
    assert loaded.answers == {"q1": "Eid promo"}
    assert loaded.output_type == "video_ad"


def test_json_field_must_be_replaced_not_changed_in_place():
    """A TRAP: changing a JSON field in place is NOT saved. Give it a new dict instead."""
    with new_session() as session:
        order = make_order()
        session.add(order)
        session.commit()
        order_id = order.id

    with new_session() as session:
        order = session.get(Order, order_id)
        order.answers["q1"] = "lost"                      # in place: the database is not told
        session.commit()
    with new_session() as session:
        assert session.get(Order, order_id).answers == {}  # nothing was saved

    with new_session() as session:
        order = session.get(Order, order_id)
        order.answers = {**order.answers, "q1": "saved"}  # a NEW dict: this is saved
        session.commit()
    with new_session() as session:
        assert session.get(Order, order_id).answers == {"q1": "saved"}


def test_set_progress_changes_step_and_time():
    order = make_order()
    before = order.updated_at
    order.set_progress("Making your image", 40)
    assert order.step_text == "Making your image"
    assert order.progress == 40
    assert order.updated_at >= before


def test_tests_use_the_test_database():
    """conftest.py switches to the test database, so your real data is never touched."""
    assert settings.DATABASE_URL.endswith("/ekattor_test")


# --- Card #32: the new upload screen fields (decision D72) ------------------

def test_order_has_new_fields():
    """Every field from the upload screen is saved and loaded back."""
    order = Order(output_type="video", quality="standard", length_seconds=10,
                  product_name="Rose Attar", description=None,
                  category="perfume", place="reel", total_credits=18)

    with new_session() as session:
        session.add(order)
        session.commit()
        order_id = order.id

    with new_session() as session:
        loaded = session.get(Order, order_id)

    assert loaded.product_name == "Rose Attar"
    assert loaded.description is None
    assert loaded.category == "perfume"
    assert loaded.place == "reel"
    assert loaded.quality == "standard"
    assert loaded.length_seconds == 10
    assert loaded.total_credits == 18


def test_new_order_defaults():
    """Fields the customer does not fill in get safe defaults."""
    order = Order(output_type="image", category="clothing", place="facebook_post")
    assert order.product_name is None      # optional
    assert order.description is None       # optional
    assert order.occasion == "regular"     # no festival auto-pick yet (D73)
    assert order.quality is None           # images have no quality
    assert order.length_seconds is None    # images have no length
    assert order.campaign_id is None       # not part of a campaign
    assert order.total_credits == 0
    assert order.paid_credits == 0


def test_description_can_be_empty():
    """An image order with no product name and no description is saved fine."""
    order = Order(output_type="image", category="food", place="story")
    with new_session() as session:
        session.add(order)
        session.commit()
        order_id = order.id
    with new_session() as session:
        assert session.get(Order, order_id).description is None


def test_old_estimate_field_is_gone():
    """estimated_credits was replaced by total_credits and paid_credits (D68)."""
    order = Order(output_type="image", category="food", place="story")
    assert not hasattr(order, "estimated_credits")


# --- Card #4: the File and VersionFile tables ---------------------------------

def save_order():
    """A small helper: save a new order and return its id."""
    order = make_order()
    with new_session() as session:
        session.add(order)
        session.commit()
        return order.id


def test_file_is_saved_for_an_order():
    """Every photo or result is one row in the files table, linked to its order."""
    order_id = save_order()
    photo = File(order_id=order_id, kind="photo", path=f"storage/orders/{order_id}/photo_1.png")

    with new_session() as session:
        session.add(photo)
        session.commit()
        file_id = photo.id                  # the database gave it a number: 1, 2, 3...

    with new_session() as session:
        loaded = session.get(File, file_id)

    assert loaded.order_id == order_id
    assert loaded.kind == "photo"
    assert loaded.approved is False         # defaults
    assert loaded.use_original is False
    assert loaded.source_id is None
    assert loaded.cost_usd == 0


def test_upgraded_photo_points_to_its_source():
    """An upgraded photo remembers which photo it came from (source_id)."""
    order_id = save_order()

    with new_session() as session:
        photo = File(order_id=order_id, kind="photo", path="photo_1.png")
        session.add(photo)
        session.commit()                    # commit first, so photo.id has a number

        upgraded = File(order_id=order_id, kind="upgraded_photo", path="upgraded_1.png",
                        source_id=photo.id, cost_usd=0.014)
        session.add(upgraded)
        session.commit()
        photo_id = photo.id
        upgraded_id = upgraded.id

    with new_session() as session:
        loaded = session.get(File, upgraded_id)
        assert loaded.source_id == photo_id
        assert session.get(File, loaded.source_id).kind == "photo"


def test_one_file_in_two_versions():
    """A shot made for version 1 is reused by version 2 (only the text changed).
    The file is saved ONCE. Two rows in version_files point to it."""
    order_id = save_order()

    with new_session() as session:
        shot = File(order_id=order_id, kind="shot", path="shot_1.mp4", fingerprint="a1b2c3d4e5f6a7b8")
        session.add(shot)
        session.commit()
        session.add(VersionFile(order_id=order_id, version=1, file_id=shot.id))
        session.add(VersionFile(order_id=order_id, version=2, file_id=shot.id))
        session.commit()
        shot_id = shot.id

    with new_session() as session:
        # select = "give me the rows where ...". Order them by version number.
        query = select(VersionFile).where(VersionFile.file_id == shot_id).order_by(VersionFile.version)
        rows = session.exec(query).all()

    versions = [row.version for row in rows]
    assert versions == [1, 2]


def test_same_file_twice_in_one_version_is_refused():
    """(order_id, version, file_id) together is the primary key, so the same
    link cannot be saved twice."""
    order_id = save_order()

    with new_session() as session:
        shot = File(order_id=order_id, kind="shot", path="shot_1.mp4")
        session.add(shot)
        session.commit()
        shot_id = shot.id

    with new_session() as session:
        session.add(VersionFile(order_id=order_id, version=1, file_id=shot_id))
        session.commit()

    with new_session() as session:
        session.add(VersionFile(order_id=order_id, version=1, file_id=shot_id))
        with pytest.raises(IntegrityError):
            session.commit()


def test_file_needs_a_real_order():
    """order_id is a foreign key: it must point to an order that exists."""
    with new_session() as session:
        session.add(File(order_id="nope1234", kind="photo", path="photo_1.png"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_tests_can_never_reach_the_real_database(monkeypatch):
    """The guard in get_engine (card #27): a test that points at a non-_test database is stopped."""
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql+psycopg://localhost/ekattor")
    with pytest.raises(RuntimeError):
        get_engine()
