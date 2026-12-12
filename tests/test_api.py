"""
test_api.py — checks the web API (cards #25, #26, #27).

Run:  .venv/bin/pytest tests/test_api.py -v

TestClient is a fake browser: it sends requests to the app directly, without a
real server. conftest.py gives every test an empty test database and a temp
storage folder, and the fake AI engines.
"""
import io

import pytest
from fastapi.testclient import TestClient
from kombu.exceptions import OperationalError
from PIL import Image
from sqlmodel import select

from app import worker
from app.db import new_session
from app.main import create_app
from app.models import Order
from app.routes import orders as orders_routes
from app.services import director, estimator, files, result_maker


@pytest.fixture
def client():
    """A fake browser talking to a fresh app (made after conftest moved storage to a temp folder)."""
    return TestClient(create_app())


def saved_order(output_type="video", place="reel", quality="standard", length_seconds=10):
    """A small helper: a saved order with one photo. Returns its id."""
    with new_session() as session:
        order = Order(output_type=output_type, category="perfume", place=place, quality=quality,
                      length_seconds=length_seconds, product_name="Rose Attar")
        session.add(order)
        session.commit()
        path = files.order_dir(order.id) / "photo_1.png"
        Image.new("RGB", (400, 600), "orange").save(path)
        files.add_file(session, order.id, "photo", path)
        return order.id


# --- Card #25: prices, health, the order view, files, CORS, /docs -----------------

def test_prices_route_returns_the_price_list(client):
    response = client.get("/api/prices")
    assert response.status_code == 200
    assert response.json() == estimator.PRICE_LIST


def test_unknown_order_is_404(client):
    response = client.get("/api/orders/nope1234")
    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_order_view_shows_the_order(client):
    order_id = saved_order()

    response = client.get(f"/api/orders/{order_id}")

    assert response.status_code == 200
    order = response.json()
    assert order["id"] == order_id
    assert order["output_type"] == "video"
    assert order["status"] == "asking"
    assert order["busy"] is False
    assert order["product_name"] == "Rose Attar"
    assert order["photos"][0]["url"] == f"/files/orders/{order_id}/photo_1.png"
    assert order["photos"][0]["upgraded_url"] is None          # not upgraded yet
    assert order["preview_image_url"] is None
    assert order["results"] == []


def test_order_view_shows_the_preview_and_upgrades(client):
    order_id = saved_order()
    with new_session() as session:
        order = session.get(Order, order_id)
        result_maker.make_preview(session, order, changes=None)

    order = client.get(f"/api/orders/{order_id}").json()

    assert order["photos"][0]["upgraded_url"].startswith(f"/files/orders/{order_id}/upgraded_")
    assert order["preview_image_url"] == f"/files/orders/{order_id}/preview_1.png"
    assert order["plan_text"]                                   # the plan in plain words


def test_order_view_shows_the_results(client):
    order_id = saved_order(output_type="image", place="facebook_post", quality=None, length_seconds=None)
    with new_session() as session:
        order = session.get(Order, order_id)
        plan, cost = director.write_plan(order, [])
        order.plan = plan.model_dump()
        result_maker.make_result(session, order)

    order = client.get(f"/api/orders/{order_id}").json()
    assert order["results"] == [{"version": 1, "url": f"/files/orders/{order_id}/result_v1.png"}]


def test_files_are_served(client):
    order_id = saved_order()
    url = client.get(f"/api/orders/{order_id}").json()["photos"][0]["url"]

    response = client.get(url)

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_health_reports_each_part(client, monkeypatch):
    def yes():
        return True

    def no():
        return False

    monkeypatch.setattr(orders_routes, "redis_is_running", yes)
    monkeypatch.setattr(orders_routes, "comfyui_is_running", no)

    response = client.get("/api/health")

    assert response.status_code == 200
    health = response.json()
    assert health["redis"] is True
    assert health["comfyui"] is False
    assert "openrouter_key" in health


def test_health_checks_are_quick_when_nothing_runs(client, monkeypatch):
    """With nothing running, each check gives up fast and says False (no crash)."""
    monkeypatch.setattr(orders_routes.settings, "REDIS_URL", "redis://127.0.0.1:1/0")
    monkeypatch.setattr(orders_routes.settings, "COMFYUI_URL", "http://127.0.0.1:1")
    health = client.get("/api/health").json()
    assert health["redis"] is False
    assert health["comfyui"] is False


def test_cors_allows_the_react_app(client):
    """The React app runs on another address, so the browser asks first ("preflight")."""
    response = client.options("/api/prices", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "GET",
    })
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_refuses_other_addresses(client):
    response = client.options("/api/prices", headers={
        "Origin": "http://evil.example",
        "Access-Control-Request-Method": "GET",
    })
    assert "access-control-allow-origin" not in response.headers


def test_docs_page_works(client):
    assert client.get("/docs").status_code == 200


# --- Card #26: create an order, upload an angle photo --------------------------------
# The jobs run at once, inside the test ("eager" mode, card #24): no Redis needed.

@pytest.fixture(autouse=True)
def eager_jobs():
    worker.celery_app.conf.task_always_eager = True
    yield
    worker.celery_app.conf.task_always_eager = False


def png_bytes(colour="orange", size=(400, 600)):
    """A small helper: a real PNG photo, as bytes, like a file from her phone."""
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, "PNG")
    return buffer.getvalue()


def create(client, form, photo=None, file_name="photo.png", content_type="image/png"):
    """A small helper: POST /api/orders with a form and a photo."""
    if photo is None:
        photo = png_bytes()
    return client.post("/api/orders", data=form, files={"photo": (file_name, photo, content_type)})


IMAGE_FORM = {"tool": "image", "category": "perfume", "place": "facebook_post",
              "product_name": "Rose Attar", "description": "12 ml, 450 taka"}
VIDEO_FORM = {"tool": "video", "category": "perfume", "place": "reel",
              "quality": "standard", "length_seconds": "10"}


def test_create_image_order(client):
    response = create(client, IMAGE_FORM)

    assert response.status_code == 202                         # "accepted, working on it"
    order = response.json()
    assert order["output_type"] == "image"
    assert order["total_credits"] == 11                        # 1 + 10, shown once (D68)
    assert order["paid_credits"] == 1                          # Next: the director
    assert order["status"] == "waiting_answers"                # the questions job ran (eager)
    assert len(order["questions"]) == 5
    assert len(order["photos"]) == 1


def test_create_video_order(client):
    order = create(client, VIDEO_FORM).json()
    assert order["output_type"] == "video"
    assert order["total_credits"] == 18                        # 1 + 2 + 15
    assert order["length_seconds"] == 10
    assert len(order["questions"]) == 6                        # with an angle photo question


def test_ad_place_makes_an_ad(client):
    form = dict(IMAGE_FORM)
    form["place"] = "meta_ad"
    assert create(client, form).json()["output_type"] == "image_ad"    # D12: no separate "ad" tool


def test_order_without_description_works(client):
    form = {"tool": "image", "category": "food", "place": "story"}
    response = create(client, form)
    assert response.status_code == 202


def test_photo_is_saved_as_png(client):
    jpeg = io.BytesIO()
    Image.new("RGB", (300, 300), "blue").save(jpeg, "JPEG")
    order = create(client, IMAGE_FORM, jpeg.getvalue(), "photo.jpg", "image/jpeg").json()
    assert order["photos"][0]["url"].endswith("photo_1.png")


def test_wrong_upload_is_400(client):
    not_a_photo = create(client, IMAGE_FORM, b"hello", "notes.txt", "text/plain")
    too_big = create(client, IMAGE_FORM, b"x" * (16 * 1024 * 1024), "big.png", "image/png")
    broken = create(client, IMAGE_FORM, b"not really a png", "photo.png", "image/png")

    for response in [not_a_photo, too_big, broken]:
        assert response.status_code == 400
        assert response.json()["detail"] == "Please upload a photo (PNG, JPG or WEBP, up to 15 MB)."


def test_reel_with_image_tool_is_422(client):
    form = dict(IMAGE_FORM)
    form["place"] = "reel"
    response = create(client, form)
    assert response.status_code == 422
    assert "video" in response.json()["detail"]


def test_video_without_length_is_422(client):
    form = dict(VIDEO_FORM)
    del form["length_seconds"]
    assert create(client, form).status_code == 422


def test_other_wrong_choices_are_422(client):
    wrong_forms = []
    for key, value in [("tool", "campaign"), ("place", "billboard"), ("quality", "ultra"),
                       ("length_seconds", "7"), ("category", "")]:
        form = dict(VIDEO_FORM)
        form[key] = value
        wrong_forms.append(form)
    image_with_quality = dict(IMAGE_FORM)
    image_with_quality["quality"] = "pro"
    wrong_forms.append(image_with_quality)
    too_long_name = dict(IMAGE_FORM)
    too_long_name["product_name"] = "x" * 81
    wrong_forms.append(too_long_name)

    for form in wrong_forms:
        response = create(client, form)
        assert response.status_code == 422, form
        assert isinstance(response.json()["detail"], str)     # one simple message


def test_wrong_choice_saves_nothing(client):
    form = dict(IMAGE_FORM)
    form["place"] = "reel"
    create(client, form)
    with new_session() as session:
        assert session.exec(select(Order)).all() == []


# Uploading the angle photo the director asked for (D64)

def test_upload_angle_photo(client):
    order = create(client, VIDEO_FORM).json()
    photo_question = order["questions"][-1]
    assert photo_question["type"] == "photo"

    response = client.post(f"/api/orders/{order['id']}/photos", data={"question_id": photo_question["id"]},
                           files={"photo": ("label.png", png_bytes("gold"), "image/png")})

    assert response.status_code == 200
    order = response.json()
    assert len(order["photos"]) == 2
    assert order["answers"][photo_question["id"]] == "photo_2.png"


def test_upload_for_a_question_that_is_not_a_photo_question_is_422(client):
    order = create(client, VIDEO_FORM).json()
    response = client.post(f"/api/orders/{order['id']}/photos", data={"question_id": "q1"},
                           files={"photo": ("label.png", png_bytes(), "image/png")})
    assert response.status_code == 422


def test_upload_at_the_wrong_step_is_409(client):
    order_id = saved_order()                                   # still "asking", not answering yet
    response = client.post(f"/api/orders/{order_id}/photos", data={"question_id": "q6"},
                           files={"photo": ("label.png", png_bytes(), "image/png")})
    assert response.status_code == 409


def test_upload_for_an_unknown_order_is_404(client):
    response = client.post("/api/orders/nope1234/photos", data={"question_id": "q6"},
                           files={"photo": ("label.png", png_bytes(), "image/png")})
    assert response.status_code == 404


def test_redis_down_gives_503_and_the_order_is_not_stuck(client, monkeypatch):
    """If the job cannot be put in the line, she gets a simple message, and nothing stays busy."""
    def redis_is_down(args=None, queue=None):
        raise OperationalError("Error 61 connecting to localhost:6379. Connection refused.")

    monkeypatch.setattr(worker.ask_questions_task, "apply_async", redis_is_down)

    response = create(client, IMAGE_FORM)

    assert response.status_code == 503
    assert response.json()["detail"] == worker.WORKER_NOT_RUNNING
    with new_session() as session:
        order = session.exec(select(Order)).first()
        assert order.busy is False                            # not stuck
        assert order.error == worker.WORKER_NOT_RUNNING       # "Try again" is possible (card #27)


# --- Card #27: answers, preview, edits, try again (the whole journey) -----------------

def answer(client, order_id, answers):
    return client.post(f"/api/orders/{order_id}/answers", json={"answers": answers})


def preview(client, order_id, body):
    return client.post(f"/api/orders/{order_id}/preview", json=body)


def set_in_database(order_id, **values):
    """A small helper: change some fields of an order directly in the database."""
    with new_session() as session:
        order = session.get(Order, order_id)
        for name in values:
            setattr(order, name, values[name])
        session.add(order)
        session.commit()


def test_full_image_ad_flow(client):
    """Upload → answers → the finished ad. All credits are taken exactly once."""
    form = dict(IMAGE_FORM)
    form["place"] = "meta_ad"
    order = create(client, form).json()
    assert order["status"] == "waiting_answers"

    response = answer(client, order["id"], {"q1": "Roses"})
    assert response.status_code == 202
    order = client.get(f"/api/orders/{order['id']}").json()

    assert order["status"] == "done"
    assert order["paid_credits"] == order["total_credits"] == 11     # 1 at Next + 10 at Generate
    assert len(order["results"]) == 1
    assert client.get(order["results"][0]["url"]).status_code == 200


def test_full_video_standard_flow(client):
    """Upload → angle photo → answers → preview → approve → the video."""
    order = create(client, VIDEO_FORM).json()
    order_id = order["id"]
    photo_question = order["questions"][-1]["id"]
    client.post(f"/api/orders/{order_id}/photos", data={"question_id": photo_question},
                files={"photo": ("label.png", png_bytes("gold"), "image/png")})

    answer(client, order_id, {"q1": "Gold studio"})
    order = client.get(f"/api/orders/{order_id}").json()
    assert order["status"] == "waiting_preview_ok"
    assert order["paid_credits"] == 3                                   # 1 + 2 (See preview)
    assert len(order["photos"]) == 2
    assert order["photos"][0]["upgraded_url"] is not None             # before / after (D65)
    assert order["preview_image_url"] is not None

    assert preview(client, order_id, {"ok": True}).status_code == 202
    order = client.get(f"/api/orders/{order_id}").json()

    assert order["status"] == "done"
    assert order["paid_credits"] == order["total_credits"] == 18
    assert order["results"][0]["url"].endswith(".mp4")


def test_skipped_photo_question_is_ok(client):
    order = create(client, VIDEO_FORM).json()
    photo_question = order["questions"][-1]["id"]

    assert answer(client, order["id"], {}).status_code == 202          # no photo uploaded

    order = client.get(f"/api/orders/{order['id']}").json()
    assert order["answers"][photo_question] == "skipped"
    assert order["status"] == "waiting_preview_ok"


def test_missing_answer_takes_default(client):
    order = create(client, IMAGE_FORM).json()
    answer(client, order["id"], {"q1": "Roses"})
    answers = client.get(f"/api/orders/{order['id']}").json()["answers"]
    assert answers["q1"] == "Roses"                                    # hers
    assert answers["q2"] == order["questions"][1]["default"]           # the default


def test_unknown_answer_id_is_422_and_names_ids(client):
    order = create(client, IMAGE_FORM).json()
    response = answer(client, order["id"], {"q1": "Roses", "q9": "x", "q42": "y"})
    assert response.status_code == 422
    assert "q42" in response.json()["detail"]
    assert "q9" in response.json()["detail"]


def test_double_click_is_409(client):
    order = create(client, IMAGE_FORM).json()
    set_in_database(order["id"], busy=True)                            # a job is still running
    response = answer(client, order["id"], {})
    assert response.status_code == 409
    assert "still working" in response.json()["detail"]


def test_preview_change_costs_extra(client):
    order = create(client, VIDEO_FORM).json()
    answer(client, order["id"], {})
    before = client.get(f"/api/orders/{order['id']}").json()

    response = preview(client, order["id"], {"ok": False, "changes": "gold cap"})

    assert response.status_code == 202
    after = client.get(f"/api/orders/{order['id']}").json()
    assert after["status"] == "waiting_preview_ok"                     # a new preview to check
    assert after["preview_image_url"] != before["preview_image_url"]
    assert after["paid_credits"] == before["paid_credits"] + 2         # the extra, shown on its button
    assert after["total_credits"] == before["total_credits"]           # the price never changes (D68)
    assert "gold cap" in after["plan_text"]


def test_change_without_text_is_422(client):
    order = create(client, VIDEO_FORM).json()
    answer(client, order["id"], {})
    assert preview(client, order["id"], {"ok": False, "changes": "  "}).status_code == 422


def test_use_original_is_saved(client):
    order = create(client, VIDEO_FORM).json()
    answer(client, order["id"], {})
    photo_id = client.get(f"/api/orders/{order['id']}").json()["photos"][0]["id"]

    preview(client, order["id"], {"ok": True, "use_original": [photo_id]})

    order = client.get(f"/api/orders/{order['id']}").json()
    assert order["photos"][0]["use_original"] is True
    assert order["status"] == "done"


def test_preview_route_409_for_image_orders(client):
    order = create(client, IMAGE_FORM).json()
    set_in_database(order["id"], status="waiting_preview_ok")
    assert preview(client, order["id"], {"ok": True}).status_code == 409


def test_edit_makes_version_2(client):
    order = create(client, IMAGE_FORM).json()
    answer(client, order["id"], {})
    done = client.get(f"/api/orders/{order['id']}").json()

    response = client.post(f"/api/orders/{order['id']}/edits", json={"changes": "make the price bigger"})

    assert response.status_code == 202
    order = client.get(f"/api/orders/{order['id']}").json()
    assert order["status"] == "done"
    assert [result["version"] for result in order["results"]] == [1, 2]
    assert order["paid_credits"] == done["paid_credits"] + 2           # "Change with AI" is extra


def test_edit_without_text_is_422_and_at_the_wrong_step_is_409(client):
    order = create(client, IMAGE_FORM).json()                          # still answering, not done
    assert client.post(f"/api/orders/{order['id']}/edits", json={"changes": "bigger"}).status_code == 409
    answer(client, order["id"], {})
    assert client.post(f"/api/orders/{order['id']}/edits", json={"changes": ""}).status_code == 422


def test_try_again_after_redis_was_down(client, monkeypatch):
    """Redis was down when she created the order (503). Now it is up: "Try again" works."""
    def redis_is_down(args=None, queue=None):
        raise OperationalError("Connection refused.")

    real_apply_async = worker.ask_questions_task.apply_async
    monkeypatch.setattr(worker.ask_questions_task, "apply_async", redis_is_down)
    assert create(client, IMAGE_FORM).status_code == 503

    # Redis is back: put back ONLY the real apply_async.
    # (Not monkeypatch.undo(): that would also undo conftest.py's safety settings, and the
    #  rest of this test would then run on the REAL dev database. It did, once.)
    monkeypatch.setattr(worker.ask_questions_task, "apply_async", real_apply_async)

    with new_session() as session:
        order_id = session.exec(select(Order)).first().id
    response = client.post(f"/api/orders/{order_id}/retry")

    assert response.status_code == 202
    order = client.get(f"/api/orders/{order_id}").json()
    assert order["status"] == "waiting_answers"
    assert order["error"] is None
    assert order["paid_credits"] == 1                                  # no double charge


def test_try_again_without_an_error_is_409(client):
    order = create(client, IMAGE_FORM).json()
    assert client.post(f"/api/orders/{order['id']}/retry").status_code == 409
