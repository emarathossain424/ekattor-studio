"""
orders.py — the API routes (the web addresses React calls).

A "route" is one address + one method, for example  GET /api/orders/a1b2c3d4.
FastAPI calls the Python function below it and sends back what it returns, as JSON.

Card #25:
    GET  /api/orders/{order_id}          everything React needs to show one order
    GET  /api/prices                     the price list (D68), so React can show the total
    GET  /api/health                     are Redis, ComfyUI and the OpenRouter key OK?
Card #26:
    POST /api/orders                     a new order: her photo and her choices
    POST /api/orders/{order_id}/photos   the angle photo the director asked for (D64)
Card #27 adds the routes that move an order on (answers, preview, edits, try again).

Every route is short: load, check, save, send work to the worker, answer.
"""
import io
from pathlib import Path

import httpx
import redis
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from PIL import Image

from app import order_flow, worker
from app.config import settings
from app.db import get_session
from app.models import Order
from app.schemas import OrderOut, order_out
from app.services import estimator, files
from app.services.result_maker import PLACE_SHAPES

# All routes here start with /api.
router = APIRouter(prefix="/api")

# How long a health check may wait before it says "not running" (in seconds).
HEALTH_TIMEOUT = 2

# --- Upload rules (Review Focus 1) ---
PHOTO_TYPES = ["image/png", "image/jpeg", "image/webp"]
MAX_PHOTO_BYTES = 15 * 1024 * 1024                  # 15 MB
BAD_PHOTO = "Please upload a photo (PNG, JPG or WEBP, up to 15 MB)."

# --- Order rules (D67, D70, D72, plan Global Constraints) ---
TOOLS = ["image", "video"]                          # "campaign" comes in card #33
VIDEO_ONLY_PLACES = ["reel", "tiktok"]
IMAGE_ONLY_PLACES = ["cover", "google_ad"]
AD_PLACES = ["meta_ad", "google_ad"]                # an ad place makes an ad (D12)
QUALITIES = ["standard", "pro"]
LENGTHS = [5, 8, 10]
MAX_NAME_LENGTH = 80
MAX_DESCRIPTION_LENGTH = 500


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


# --- Card #26: a new order ---------------------------------------------------------------

@router.post("/orders", response_model=OrderOut, status_code=202)
def create_order(
    photo: UploadFile = File(...),
    # tool, category and place default to "" (not "required"), so OUR check answers when one
    # is empty or missing, with one simple message, instead of FastAPI's technical error list.
    tool: str = Form(""),
    category: str = Form(""),
    place: str = Form(""),
    product_name: str | None = Form(None),
    description: str | None = Form(None),
    occasion: str = Form("regular"),
    quality: str | None = Form(None),
    length_seconds: int | None = Form(None),
    session=Depends(get_session),
):
    """A new order from the upload screen. Answers 202 at once; the questions come in the background."""
    # 1. Check everything BEFORE saving anything.
    photo_bytes = read_photo(photo)
    problem = check_choices(tool, category, place, product_name, description, quality, length_seconds)
    if problem is not None:
        raise HTTPException(status_code=422, detail=problem)

    # 2. The order, with its price (shown once, D68) and the first credit taken (Next, D69).
    order = Order(output_type=output_type_for(tool, place), category=category, place=place,
                  product_name=product_name, description=description, occasion=occasion,
                  quality=quality, length_seconds=length_seconds)
    order.total_credits = estimator.order_total([order])
    order.paid_credits = estimator.PRICE_LIST["director"]
    session.add(order)
    session.commit()

    # 3. Her photo, saved as PNG, and a row in the files table.
    save_photo(session, order, photo_bytes, question_id=None)

    # 4. The director's questions, in the background (card #24).
    send_job(session, worker.ask_questions_task, order)
    session.refresh(order)                  # read it again: the job may have changed it already
    return order_out(session, order)


@router.post("/orders/{order_id}/photos", response_model=OrderOut)
def upload_angle_photo(
    order_id: str,
    photo: UploadFile = File(...),
    question_id: str = Form(...),
    session=Depends(get_session),
):
    """The angle photo the director asked for ("Add a close-up of the label", D64)."""
    order = load_order(session, order_id)
    check_step(order, "photos")
    photo_bytes = read_photo(photo)

    if not is_photo_question(order, question_id):
        raise HTTPException(status_code=422, detail=f'Question "{question_id}" does not ask for a photo.')

    row = save_photo(session, order, photo_bytes, question_id)

    # Her answer to the photo question is the name of the new photo.
    answers = dict(order.answers)           # a NEW dict, so the database saves it (card #3)
    answers[question_id] = Path(row.path).name
    order.answers = answers
    session.add(order)
    session.commit()
    return order_out(session, order)


# --- Small helpers for the routes ----------------------------------------------------------

def load_order(session, order_id):
    """The order, or a 404 answer."""
    order = session.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def send_job(session, job, order):
    """Send a job to the worker. If the worker's waiting line (Redis) is down, answer 503.

    worker.send has already cleared busy and saved the message on the order, so it is not stuck.
    """
    try:
        worker.send(session, job, order)
    except worker.WorkerNotRunning as error:
        raise HTTPException(status_code=503, detail=str(error))


def check_step(order, action):
    """Is this action allowed now (card #5)? If not, a 409 answer with a simple message."""
    try:
        order_flow.require(order, action)
    except order_flow.FlowError as error:
        raise HTTPException(status_code=409, detail=str(error))


def read_photo(photo):
    """The uploaded photo's bytes, or a 400 answer. It must be a real PNG, JPG or WEBP, up to 15 MB."""
    if photo.content_type not in PHOTO_TYPES:
        raise HTTPException(status_code=400, detail=BAD_PHOTO)

    photo_bytes = photo.file.read()
    if len(photo_bytes) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=400, detail=BAD_PHOTO)

    # The name and type can lie. Pillow must really be able to open it.
    try:
        with Image.open(io.BytesIO(photo_bytes)) as picture:
            picture.verify()
    except Exception:
        raise HTTPException(status_code=400, detail=BAD_PHOTO)
    return photo_bytes


def check_choices(tool, category, place, product_name, description, quality, length_seconds):
    """The first problem with her choices, in simple words, or None if all is fine."""
    if tool not in TOOLS:
        return 'Pick "image" or "video".'
    if category.strip() == "":
        return "Pick a category."
    if place not in PLACE_SHAPES:
        return f'"{place}" is not a place we know.'
    if tool == "image" and place in VIDEO_ONLY_PLACES:
        return f"A {place} is a video. Pick Video."
    if tool == "video" and place in IMAGE_ONLY_PLACES:
        return f"A {place} is an image. Pick Image."

    if tool == "video":
        if quality not in QUALITIES:
            return "Pick Standard or Pro."
        if length_seconds not in LENGTHS:
            return "Pick 5, 8 or 10 seconds."
    else:
        if quality is not None or length_seconds is not None:
            return "Quality and length are only for videos."

    if product_name is not None and len(product_name) > MAX_NAME_LENGTH:
        return f"The product name can be at most {MAX_NAME_LENGTH} letters."
    if description is not None and len(description) > MAX_DESCRIPTION_LENGTH:
        return f"The product description can be at most {MAX_DESCRIPTION_LENGTH} letters."
    return None


def output_type_for(tool, place):
    """image or video, and an ad if the place is an ad place (D12)."""
    if place in AD_PLACES:
        return tool + "_ad"                 # "image_ad" or "video_ad"
    return tool


def save_photo(session, order, photo_bytes, question_id):
    """Save her photo as photo_<n>.png, and its row in the files table. Return the row."""
    number = len(files.photo_rows(session, order.id)) + 1
    path = files.order_dir(order.id) / f"photo_{number}.png"
    picture = Image.open(io.BytesIO(photo_bytes)).convert("RGB")
    picture.save(path, "PNG")
    return files.add_file(session, order.id, "photo", path, note=question_id)


def is_photo_question(order, question_id):
    """True if the director asked this question as a photo question."""
    for question in order.questions:
        if question["id"] == question_id and question["type"] == "photo":
            return True
    return False
