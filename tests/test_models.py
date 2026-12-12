"""
test_models.py — checks that orders are saved in PostgreSQL and loaded back correctly.

Run:  .venv/bin/pytest tests/test_models.py -v

conftest.py gives every test empty tables in the TEST database (ekattor_test).
"""
from app.config import settings
from app.db import new_session
from app.models import Order


def make_order():
    """A small helper: a new order with only the fields the customer gives."""
    return Order(output_type="video_ad", quality="standard",
                 description="Royal Attar is an alcohol-free attar made with oud and rose.")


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
