"""
test_order_flow.py — checks which customer action is allowed in which order status.

Run:  .venv/bin/pytest tests/test_order_flow.py -v

These tests do not use the database. They only make Order objects in memory.
"""
import pytest

from app import order_flow
from app.models import Order


def make_image_order(status):
    """A small helper: an image order in the given status."""
    return Order(output_type="image", category="perfume", place="facebook_post", status=status)


def make_video_order(status):
    """A small helper: a video order in the given status."""
    return Order(output_type="video", quality="standard", length_seconds=10,
                 category="perfume", place="reel", status=status)


# --- Which way does the order go after the answers? ------------------------

def test_image_answers_go_to_result():
    """Images have no preview screen (D46): after the answers, make the image."""
    order = make_image_order("waiting_answers")
    assert order_flow.after_answers(order) == "making_result"


def test_video_answers_go_to_preview():
    """Videos show a preview first (D46)."""
    order = make_video_order("waiting_answers")
    assert order_flow.after_answers(order) == "making_preview"


def test_ad_orders_follow_their_type():
    """An image ad works like an image, a video ad like a video."""
    assert order_flow.after_answers(Order(output_type="image_ad", category="food",
                                          place="meta_ad", status="waiting_answers")) == "making_result"
    assert order_flow.after_answers(Order(output_type="video_ad", category="food",
                                          place="meta_ad", status="waiting_answers")) == "making_preview"


# --- Which action is allowed when? ------------------------------------------

def test_answers_allowed_only_when_waiting_for_answers():
    assert order_flow.allowed(make_image_order("waiting_answers"), "answers") is True
    assert order_flow.allowed(make_image_order("asking"), "answers") is False
    assert order_flow.allowed(make_image_order("done"), "answers") is False


def test_extra_photo_allowed_only_when_waiting_for_answers():
    """She uploads an angle photo while she answers the questions (D64)."""
    assert order_flow.allowed(make_video_order("waiting_answers"), "photos") is True
    assert order_flow.allowed(make_video_order("waiting_preview_ok"), "photos") is False


def test_preview_allowed_for_video_waiting_for_ok():
    assert order_flow.allowed(make_video_order("waiting_preview_ok"), "preview") is True


def test_preview_not_allowed_for_image_orders():
    """Even in the right status, an image order has no preview."""
    assert order_flow.allowed(make_image_order("waiting_preview_ok"), "preview") is False


def test_edits_only_when_done():
    assert order_flow.allowed(make_video_order("done"), "edits") is True
    assert order_flow.allowed(make_video_order("making_result"), "edits") is False


def test_nothing_allowed_while_busy():
    """While a worker is working (busy), every action waits. This stops double clicks."""
    order = make_image_order("waiting_answers")
    order.busy = True
    assert order_flow.allowed(order, "answers") is False


def test_unknown_action_is_not_allowed():
    assert order_flow.allowed(make_image_order("done"), "dance") is False


# --- require(): the same check, but it stops with a simple message ----------

def test_require_passes_when_allowed():
    order_flow.require(make_image_order("waiting_answers"), "answers")   # no error


def test_require_raises_flow_error_with_simple_message():
    with pytest.raises(order_flow.FlowError) as error:
        order_flow.require(make_image_order("asking"), "answers")
    assert "not ready" in str(error.value)


def test_require_says_busy_when_busy():
    order = make_image_order("waiting_answers")
    order.busy = True
    with pytest.raises(order_flow.FlowError) as error:
        order_flow.require(order, "answers")
    assert "still working" in str(error.value)
