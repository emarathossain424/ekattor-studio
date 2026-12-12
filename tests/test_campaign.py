"""
test_campaign.py — checks the Campaign (card #33, D38, D67, D70).

A Campaign is one upload with several places. It makes one order per place.
The first video order (or the first order, if there is no video) is the LEAD:
it gets the questions and the preview. The others WAIT, then make their item at Generate.

Run:  .venv/bin/pytest tests/test_campaign.py -v
All AI engines are fake (conftest.py), so these tests cost nothing.
"""
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import order_flow, worker
from app.db import new_session
from app.main import create_app
from app.models import Order
from app.services import campaign, files
from tests.test_api import answer, create, preview


@pytest.fixture
def client():
    return TestClient(create_app())


@pytest.fixture(autouse=True)
def eager_jobs():
    """The jobs run at once, inside the test ("eager" mode, card #24): no Redis needed."""
    worker.celery_app.conf.task_always_eager = True
    yield
    worker.celery_app.conf.task_always_eager = False


# Facebook post (image) + Reel (video), Standard 10 s. Total 1 + 2 + 10 + 15 = 28.
MIXED_FORM = {"tool": "campaign", "category": "perfume", "places": "facebook_post,reel",
              "product_name": "Rose Attar", "quality": "standard", "length_seconds": "10"}
# Facebook post + Meta ad: images only. Total 1 + 10 + 10 = 21. No preview.
IMAGES_FORM = {"tool": "campaign", "category": "perfume", "places": "facebook_post,meta_ad",
               "product_name": "Rose Attar"}


def campaign_view(client, campaign_id):
    response = client.get(f"/api/campaigns/{campaign_id}")
    assert response.status_code == 200
    return response.json()


# --- Small helpers in app/services/campaign.py ---------------------------------------

def test_kind_for_place():
    assert campaign.kind_for_place("reel") == "video"
    assert campaign.kind_for_place("tiktok") == "video"
    assert campaign.kind_for_place("facebook_post") == "image"
    assert campaign.kind_for_place("meta_ad") == "image"


def test_lead_place_is_the_first_video_place():
    assert campaign.lead_place(["facebook_post", "reel", "tiktok"]) == "reel"
    assert campaign.lead_place(["story", "facebook_post"]) == "story"     # no video: the first


def test_has_a_video():
    assert campaign.has_a_video(["facebook_post", "reel"]) is True
    assert campaign.has_a_video(["facebook_post", "meta_ad"]) is False


def test_split_places():
    assert campaign.split_places(" facebook_post, reel ,") == ["facebook_post", "reel"]
    assert campaign.split_places("") == []


# --- Making a Campaign ---------------------------------------------------------------

def test_create_campaign_makes_one_order_per_place(client):
    response = create(client, MIXED_FORM)

    assert response.status_code == 202
    lead = response.json()
    assert lead["place"] == "reel"                          # the video place leads
    assert lead["campaign_id"] == lead["id"]                # the lead's id is the campaign's id
    assert lead["status"] == "waiting_answers"              # questions are ready (eager worker)
    assert lead["total_credits"] == 18                      # director 1 + preview 2 + reel 15
    assert lead["paid_credits"] == 1                        # Next

    view = campaign_view(client, lead["campaign_id"])
    assert view["lead_id"] == lead["id"]
    assert view["status"] == "waiting_answers"
    assert view["total_credits"] == 28                      # the card's example
    assert view["paid_credits"] == 1
    assert len(view["items"]) == 2

    post = view["items"][1]
    assert post["place"] == "facebook_post"
    assert post["output_type"] == "image"
    assert post["quality"] is None                          # quality is only for the video
    assert post["status"] == "waiting_campaign"
    assert post["total_credits"] == 10
    assert post["paid_credits"] == 0
    assert post["questions"] == []                          # the director ran only once
    assert len(post["photos"]) == 1                         # her photo is in every order


def test_meta_ad_in_a_campaign_is_an_image_ad(client):
    lead = create(client, IMAGES_FORM).json()
    view = campaign_view(client, lead["campaign_id"])
    assert view["items"][0]["output_type"] == "image"        # facebook_post leads (no video)
    assert view["items"][1]["output_type"] == "image_ad"
    assert view["total_credits"] == 21


@pytest.mark.parametrize("form_change, message", [
    ({"places": ""}, "Pick at least one place."),
    ({"places": "facebook_post,moon"}, '"moon" is not a place we know.'),
    ({"places": "reel,reel"}, "Pick each place only once."),
    ({"quality": None}, "Pick Standard or Pro."),
    ({"length_seconds": "7"}, "Pick 5, 8 or 10 seconds."),
    ({"place": "reel"}, 'For a Campaign, send the places in "places", not "place".'),
])
def test_bad_campaign_choices_are_422(client, form_change, message):
    form = dict(MIXED_FORM)
    for name in form_change:
        if form_change[name] is None:
            del form[name]
        else:
            form[name] = form_change[name]

    response = create(client, form)

    assert response.status_code == 422
    assert response.json()["detail"] == message


def test_images_only_campaign_refuses_quality(client):
    form = dict(IMAGES_FORM)
    form["quality"] = "standard"
    response = create(client, form)
    assert response.status_code == 422
    assert response.json()["detail"] == "Quality and length are only for videos."


def test_places_is_only_for_campaigns(client):
    form = {"tool": "image", "category": "perfume", "place": "story", "places": "story,reel"}
    response = create(client, form)
    assert response.status_code == 422
    assert response.json()["detail"] == '"places" is only for a Campaign.'


# --- The whole journey ---------------------------------------------------------------

def test_full_mixed_campaign(client):
    """The card's "Done when": Facebook post + Reel → 1 PNG and 1 MP4, paid == total == 28."""
    lead = create(client, MIXED_FORM).json()
    lead_id = lead["id"]

    answer(client, lead_id, {"q1": "Gold studio"})
    view = campaign_view(client, lead_id)
    assert view["status"] == "waiting_preview_ok"
    assert view["paid_credits"] == 3                       # 1 + 2 (See preview)
    assert view["items"][1]["status"] == "waiting_campaign"  # still waiting for Generate

    assert preview(client, lead_id, {"ok": True}).status_code == 202
    view = campaign_view(client, lead_id)

    assert view["status"] == "done"
    assert view["paid_credits"] == view["total_credits"] == 28
    reel = view["items"][0]
    post = view["items"][1]
    assert reel["results"][0]["url"].endswith(".mp4")
    assert post["results"][0]["url"].endswith(".png")
    assert post["answers"] == reel["answers"]               # her answers were copied


def test_full_images_only_campaign(client):
    """No video: no preview. Her answers start every item at once."""
    lead = create(client, IMAGES_FORM).json()

    answer(client, lead["id"], {})
    view = campaign_view(client, lead["campaign_id"])

    assert view["status"] == "done"
    assert view["paid_credits"] == view["total_credits"] == 21
    for item in view["items"]:
        assert item["results"][0]["url"].endswith(".png")


def test_waiting_item_refuses_the_lead_actions(client):
    lead = create(client, MIXED_FORM).json()
    post_id = campaign_view(client, lead["id"])["items"][1]["id"]

    response = answer(client, post_id, {"q1": "Roses"})

    assert response.status_code == 409


def test_one_item_can_be_edited_alone(client):
    """After Generate, each item is a normal order: "Change with AI" works on one item."""
    lead = create(client, IMAGES_FORM).json()
    answer(client, lead["id"], {})
    post_id = campaign_view(client, lead["id"])["items"][1]["id"]

    response = client.post(f"/api/orders/{post_id}/edits", json={"changes": "bigger price"})

    assert response.status_code == 202
    view = campaign_view(client, lead["id"])
    assert len(view["items"][1]["results"]) == 2           # version 2 of that item only
    assert len(view["items"][0]["results"]) == 1


def test_unknown_campaign_is_404(client):
    response = client.get("/api/campaigns/nope1234")
    assert response.status_code == 404
    assert response.json()["detail"] == "Campaign not found"


def test_a_normal_order_is_not_a_campaign(client):
    order = create(client, {"tool": "image", "category": "perfume", "place": "story"}).json()
    assert order["campaign_id"] is None
    assert client.get(f"/api/campaigns/{order['id']}").status_code == 404


# --- The same style: the lead's preview is a reference for every item ------------------

def test_item_uses_the_lead_preview_as_reference():
    with new_session() as session:
        lead = Order(output_type="video", category="perfume", place="reel")
        session.add(lead)
        session.commit()
        lead.campaign_id = lead.id
        post = Order(output_type="image", category="perfume", place="facebook_post",
                     campaign_id=lead.id, status=order_flow.WAITING_CAMPAIGN)
        session.add(lead)
        session.add(post)
        session.commit()

        preview_path = files.order_dir(lead.id) / "preview_1.png"
        Image.new("RGB", (100, 100), "gold").save(preview_path)
        row = files.add_file(session, lead.id, "preview_image", preview_path)
        row.approved = True
        session.add(row)
        photo_path = files.order_dir(post.id) / "photo_1.png"
        Image.new("RGB", (100, 100), "orange").save(photo_path)
        files.add_file(session, post.id, "photo", photo_path)
        session.commit()

        references = files.reference_images(session, post)

    assert references[0] == preview_path                    # the lead's preview first
    assert references[1] == photo_path                      # then the item's own photo
