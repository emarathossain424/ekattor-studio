"""
orders.py — the API routes (the web addresses React calls).

A "route" is one address + one method, for example  GET /api/orders/a1b2c3d4.
FastAPI calls the Python function below it and sends back what it returns, as JSON.

This card (#25):
    GET /api/orders/{order_id}   everything React needs to show one order
    GET /api/prices              the price list (D68), so React can show the total
    GET /api/health              are Redis, ComfyUI and the OpenRouter key OK?
Cards #26 and #27 add the routes that create and change orders.

Every route is short: load, check, save, send work to the worker, answer.
"""
import httpx
import redis
from fastapi import APIRouter, Depends, HTTPException

from app.config import settings
from app.db import get_session
from app.models import Order
from app.schemas import OrderOut, order_out
from app.services import estimator

# All routes here start with /api.
router = APIRouter(prefix="/api")

# How long a health check may wait before it says "not running" (in seconds).
HEALTH_TIMEOUT = 2


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: str, session=Depends(get_session)):
    """Everything React needs to show one order. React asks this every 2 seconds."""
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order_out(session, order)


@router.get("/prices")
def get_prices():
    """The price list in credits, so the upload screen can show the total (D68, D69)."""
    return estimator.PRICE_LIST


@router.get("/health")
def get_health():
    """Is every part we need ready? Each check gives up after HEALTH_TIMEOUT seconds."""
    return {
        "redis": redis_is_running(),
        "comfyui": comfyui_is_running(),
        "openrouter_key": settings.OPENROUTER_API_KEY != "",
    }


def redis_is_running():
    """True if Redis (the waiting lines for the worker) answers."""
    try:
        connection = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=HEALTH_TIMEOUT,
                                          socket_timeout=HEALTH_TIMEOUT)
        return connection.ping()
    except redis.RedisError:
        return False


def comfyui_is_running():
    """True if ComfyUI (AI video on this Mac) answers. Only needed for Pro video."""
    try:
        response = httpx.get(settings.COMFYUI_URL + "/system_stats", timeout=HEALTH_TIMEOUT)
        return response.status_code == 200
    except httpx.HTTPError:
        return False
