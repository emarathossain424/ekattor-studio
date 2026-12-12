"""
test_estimator.py — checks the price list and the order total (D68).

Run:  .venv/bin/pytest tests/test_estimator.py -v

These tests use no database. They only make Order objects in memory.
"""
import pytest

from app.models import Order
from app.services import estimator


def image_order(output_type="image", place="facebook_post"):
    return Order(output_type=output_type, category="perfume", place=place)


def video_order(quality="standard", length_seconds=10, output_type="video", place="reel"):
    return Order(output_type=output_type, quality=quality, length_seconds=length_seconds,
                 category="perfume", place=place)


# --- The price of one item ---------------------------------------------------------

def test_item_prices():
    assert estimator.item_price(image_order()) == 10
    assert estimator.item_price(video_order("standard", 5)) == 10
    assert estimator.item_price(video_order("standard", 8)) == 13
    assert estimator.item_price(video_order("standard", 10)) == 15
    assert estimator.item_price(video_order("pro", 5)) == 30
    assert estimator.item_price(video_order("pro", 8)) == 48
    assert estimator.item_price(video_order("pro", 10)) == 60


def test_ad_costs_same_as_plain():
    assert estimator.item_price(image_order("image_ad", "meta_ad")) == estimator.item_price(image_order())
    assert (estimator.item_price(video_order(output_type="video_ad", place="meta_ad"))
            == estimator.item_price(video_order()))


def test_pro_costs_more_than_standard():
    assert estimator.item_price(video_order("pro", 10)) > estimator.item_price(video_order("standard", 10))


def test_unknown_length_is_refused():
    with pytest.raises(ValueError):
        estimator.item_price(video_order("standard", 7))


# --- The total she sees once on the upload screen ---------------------------------

def test_image_total_is_11():
    """1 (director) + 10 (image). No preview for images."""
    assert estimator.order_total([image_order()]) == 11


def test_video_standard_10s_total_is_18():
    """1 (director) + 2 (preview) + 15 (video)."""
    assert estimator.order_total([video_order("standard", 10)]) == 18


def test_campaign_example_is_28():
    """Facebook post + Reel Standard 10 s: 1 + 2 + 10 + 15. Director and preview only once."""
    campaign = [image_order(place="facebook_post"), video_order("standard", 10, place="reel")]
    assert estimator.order_total(campaign) == 28


def test_campaign_with_only_images_has_no_preview():
    """Facebook post + Meta ad: 1 + 10 + 10 = 21."""
    campaign = [image_order(place="facebook_post"), image_order("image_ad", "meta_ad")]
    assert estimator.order_total(campaign) == 21


def test_campaign_with_two_videos_has_one_preview():
    """Reel + Story video, both Standard 10 s: 1 + 2 + 15 + 15 = 33."""
    campaign = [video_order(place="reel"), video_order(place="story")]
    assert estimator.order_total(campaign) == 33


# --- What each button takes ------------------------------------------------------

def test_parts_of_a_video_add_up_to_the_total():
    order = video_order("standard", 10)
    order.total_credits = estimator.order_total([order])
    taken = estimator.PRICE_LIST["director"] + estimator.PRICE_LIST["preview"] + estimator.rest_after_preview(order)
    assert taken == order.total_credits == 18
    assert estimator.rest_after_preview(order) == 15            # what "Generate" takes


def test_rest_for_an_image_is_everything_after_the_director():
    order = image_order()
    order.total_credits = estimator.order_total([order])
    assert estimator.rest_after_preview(order) == 10            # 11 − 1 (no preview)


# --- Owner helpers: turning a real cost into a price --------------------------------

def test_formula_example_is_60_credits():
    """The spec example: $0.16 × margin 3 ÷ $0.008 per credit = 60."""
    assert estimator.to_credits(0.16) == 60


def test_to_credits_rounds_up():
    assert estimator.to_credits(0.0101) == 4                    # 3.79 → 4


def test_to_credits_is_not_fooled_by_tiny_decimal_errors():
    """In Python, 0.2 × 3 ÷ 0.008 is 75.00000000000001, not 75.
    Rounding up blindly would give 76. We must get 75."""
    assert estimator.to_credits(0.2) == 75


def test_estimate_cost_counts_the_pictures():
    """Standard 10 s: director + upgrade + preview + 3 scenes = director + 5 pictures."""
    cost = estimator.estimate_cost(video_order("standard", 10), director_cost=0.005,
                                   picture_cost=0.034, video_cost_per_second=0.032)
    assert round(cost, 4) == round(0.005 + 5 * 0.034, 4)


def test_estimate_cost_for_pro_adds_video_seconds():
    """Pro 10 s: director + upgrade + preview + 2 start pictures + 10 s of video."""
    cost = estimator.estimate_cost(video_order("pro", 10), director_cost=0.005,
                                   picture_cost=0.034, video_cost_per_second=0.032)
    assert round(cost, 4) == round(0.005 + 4 * 0.034 + 10 * 0.032, 4)


def test_estimate_cost_for_an_image():
    cost = estimator.estimate_cost(image_order(), director_cost=0.005, picture_cost=0.034,
                                   video_cost_per_second=0.032)
    assert round(cost, 4) == round(0.005 + 0.034, 4)
