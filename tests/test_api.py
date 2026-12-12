"""
test_api.py — checks the web API (cards #25, #26, #27).

Run:  .venv/bin/pytest tests/test_api.py -v

TestClient is a fake browser: it sends requests to the app directly, without a
real server. conftest.py gives every test an empty test database and a temp
storage folder, and the fake AI engines.
"""
import pytest
from fastapi.testclient import TestClient
from PIL import Image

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
