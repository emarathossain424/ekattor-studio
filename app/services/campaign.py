"""
campaign.py — small helpers for a Campaign (card #33, D38, D67, D70).

A Campaign is ONE upload with SEVERAL places, for example a Facebook post and a Reel.
It makes one order per place. All of them have the same campaign_id.

THE LEAD ORDER (decided by the owner, 12 Dec 2026)
One order of the set is the LEAD. It works like a normal order: the director asks
the questions on it, and (if the set has a video) it gets the preview.
The lead is the first video place, or the first place if there is no video,
so the preview is always on the lead.

How do we know which order is the lead? Its id IS the campaign id:
    lead.campaign_id == lead.id          ← the lead
    item.campaign_id == lead.id          ← every other item of the set

The other items wait (status "waiting_campaign"). At Generate, the API copies her
answers to them and starts them (start_items in app/routes/orders.py).

Example: Facebook post + Reel, Standard 10 s
    order a1b2c3d4  reel           lead   total 18 = director 1 + preview 2 + video 15
    order e5f6a7b8  facebook_post  item   total 10 = image 10
                                          campaign total 28
"""
from sqlmodel import select

from app import order_flow
from app.models import Order

# Places that are always a video in a Campaign (the place cards in D70).
# Every other place is an image.
VIDEO_PLACES = ["reel", "tiktok"]


def split_places(places_text):
    """ "facebook_post, reel" → ["facebook_post", "reel"]. Empty parts are dropped."""
    places = []
    for part in places_text.split(","):
        place = part.strip()
        if place != "":
            places.append(place)
    return places


def kind_for_place(place):
    """ "video" or "image": what the place card shows (D70)."""
    if place in VIDEO_PLACES:
        return "video"
    return "image"


def has_a_video(places):
    """True if at least one place is a video place."""
    for place in places:
        if kind_for_place(place) == "video":
            return True
    return False


def lead_place(places):
    """The place of the lead order: the first video place, or the first place."""
    for place in places:
        if kind_for_place(place) == "video":
            return place
    return places[0]


def is_lead(order):
    """True if this order is the lead of a Campaign."""
    return order.campaign_id is not None and order.campaign_id == order.id


def orders_of(session, campaign_id):
    """Every order of a Campaign, the lead first, then the others in the order they were made."""
    query = (select(Order)
             .where(Order.campaign_id == campaign_id)
             .order_by(Order.created_at, Order.id))
    orders = session.exec(query).all()

    lead_first = []
    for order in orders:
        if is_lead(order):
            lead_first.append(order)
    for order in orders:
        if not is_lead(order):
            lead_first.append(order)
    return lead_first


def waiting_items(session, lead):
    """The items of the lead's Campaign that are still waiting for Generate."""
    items = []
    for order in orders_of(session, lead.campaign_id):
        if order.status == order_flow.WAITING_CAMPAIGN:
            items.append(order)
    return items


def campaign_status(orders):
    """One status for the whole set, for React.

    Before Generate: the lead's status (asking, waiting_answers, ...).
    After Generate:  "done" when every item is done and not busy, else "making_result".
    """
    lead = orders[0]
    if lead.status != order_flow.MAKING_RESULT and lead.status != order_flow.DONE:
        return lead.status

    for order in orders:
        if order.status != order_flow.DONE or order.busy:
            return order_flow.MAKING_RESULT
    return order_flow.DONE
