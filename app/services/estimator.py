"""
estimator.py — the price list, and the total she sees once on the upload screen (D68, D69).

The price never changes after the order is made. Answers and plan changes cannot
change it. Only an extra preview change adds credits (shown on its own button).

    total = order_total([order])            # one order (Image or Video)
    total = order_total([post, reel])       # a Campaign: several orders, one total
    rest  = rest_after_preview(order)       # what the "Generate" button takes

Credits are taken at 3 points (D69): Next (director), See preview (video only),
Generate (the rest). Together they are exactly the total.

The prices below are EXAMPLES (D2, D73). The real prices are set after the models
are chosen. The owner helpers at the end (estimate_cost, to_credits) help with that.
"""
import math

from app import order_flow
from app.config import settings

# The price list, in credits (1 credit is about 1 taka). Change prices here.
PRICE_LIST = {
    "director": 1,              # Next: the director reads her photo and writes questions
    "preview": 2,               # See preview: upgraded photos + plan + preview image (video only)
    "preview_change": 2,        # each change on the preview screen (extra, not in the total)
    "edit": 2,                  # each "Change with AI" on the result (extra, not in the total, D45)
    "image": 10,                # the final image (image or image ad)
    "video_standard_5": 10,     # Standard video, 5 seconds
    "video_standard_8": 13,
    "video_standard_10": 15,
    "video_pro_5": 30,          # Pro video, 5 seconds
    "video_pro_8": 48,
    "video_pro_10": 60,
}


def item_price(order):
    """The price of the image or video itself (without director and preview)."""
    if not order_flow.is_video(order):
        return PRICE_LIST["image"]

    # A video: the name in the price list is built from quality and length.
    # Example: quality "standard", 10 seconds → "video_standard_10"
    price_name = f"video_{order.quality}_{order.length_seconds}"
    if price_name not in PRICE_LIST:
        raise ValueError(f"No price for a {order.quality} video of {order.length_seconds} seconds.")
    return PRICE_LIST[price_name]


def order_total(orders):
    """The full price for one order (a list of 1) or a Campaign (a list of several).

    total = director (once) + preview (once, only if any item is a video) + every item
    """
    total = PRICE_LIST["director"]

    has_a_video = False
    for order in orders:
        total = total + item_price(order)
        if order_flow.is_video(order):
            has_a_video = True

    if has_a_video:
        total = total + PRICE_LIST["preview"]
    return total


def rest_after_preview(order):
    """What "Generate" takes: the total minus the director and the preview (if any)."""
    rest = order.total_credits - PRICE_LIST["director"]
    if order_flow.is_video(order):
        rest = rest - PRICE_LIST["preview"]
    return rest


# --- Owner helpers: from a real cost to a price -----------------------------------
# Not used for customers. They help the owner choose the numbers in PRICE_LIST.

def estimate_cost(order, director_cost, picture_cost, video_cost_per_second):
    """Our cost in US dollars for one order.

    director_cost          the director's calls for one order, for example 0.005
    picture_cost           one AI picture, MEASURED (model-lab or usage.cost), for example 0.034
                           (OpenRouter's price list has no price per picture, see card #8)
    video_cost_per_second  Pro video, for example 0.032 (Grok Imagine 1.5 Lite)
    """
    cost = director_cost + picture_count(order) * picture_cost
    if order_flow.is_video(order) and order.quality == "pro":
        cost = cost + order.length_seconds * video_cost_per_second
    return cost


def picture_count(order):
    """How many AI pictures one order makes (the same counts as the director's plans).

    Image:          1 final picture
    Standard video: 1 upgrade + 1 preview + 2 scenes (5 s) or 3 scenes (8 or 10 s)
    Pro video:      1 upgrade + 1 preview + 1 start picture per shot (1 for 5 s, else 2)
    """
    if not order_flow.is_video(order):
        return 1

    upgrade_and_preview = 2
    if order.quality == "pro":
        if order.length_seconds == 5:
            return upgrade_and_preview + 1
        return upgrade_and_preview + 2

    if order.length_seconds == 5:
        return upgrade_and_preview + 2
    return upgrade_and_preview + 3


def to_credits(cost_usd):
    """A price in credits for a real cost: cost × margin ÷ value of 1 credit, rounded UP.

    Example: $0.16 × 3 ÷ $0.008 = 60 credits.
    """
    credits = cost_usd * settings.CREDIT_MARGIN / settings.CREDIT_VALUE_USD
    # Computers store decimals a tiny bit wrong: 0.2 × 3 ÷ 0.008 = 75.00000000000001.
    # Rounding to 6 decimals first removes that, so we do not round 75 up to 76.
    credits = round(credits, 6)
    return math.ceil(credits)
