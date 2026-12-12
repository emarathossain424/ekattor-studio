"""
openrouter.py — the ONLY file that talks to OpenRouter (the AI service).

OpenRouter is one web address that gives us many AI models (Gemini, Claude,
Flux...). We send a request over the internet and get an answer back.

It has 2 main jobs:

1. chat_json()  (card #6)
    Send text (and maybe photos) to a model, get JSON back, and the real cost.

    answer, cost = chat_json(
        model="google/gemini-3.1-flash-lite",
        system="You are an ad director. Answer in JSON.",
        text="Here is the product.",
        images=[Path("storage/orders/a1b2c3d4/photo_1.png")],
        schema={...},                 # the shape the JSON answer must have
    )
    # answer = {"questions": [...]}   (a Python dict)
    # cost   = 0.0013                 (US dollars)

2. make_image()  (card #7)
    Ask an image model for a picture, save it as a PNG file, return the real cost.

    cost = make_image(
        model=settings.IMAGE_MODEL,
        api=settings.IMAGE_API,       # "images" (Flux, Seedream) or "chat" (Gemini)
        prompt="The same bottle on a gold table, warm light",
        references=[Path("storage/orders/a1b2c3d4/photo_1.png")],
        out_path=Path("storage/orders/a1b2c3d4/preview_1.png"),
        aspect_ratio="9:16",
    )

3. get_prices()  (card #8)
    The price of every model, in US dollars per token. Downloaded at most
    once a day; a copy is kept in storage/prices.json.

    prices = get_prices()
    prices["google/gemini-3.1-flash-lite"]   # {"prompt": 2.5e-07, "completion": 1.5e-06, "image_output": 0}
"""
import base64
import io
import json
import time

import httpx
from PIL import Image

from app.config import settings

# The address of OpenRouter's API. Every request starts with this.
API_URL = "https://openrouter.ai/api/v1"

# How long we wait for an answer before we give up (in seconds).
CHAT_TIMEOUT = 120
IMAGE_TIMEOUT = 300          # making a picture is slower
PRICES_TIMEOUT = 60

# Keep the price copy for 1 day (in seconds: 24 hours x 60 minutes x 60 seconds).
PRICES_MAX_AGE = 24 * 60 * 60


class OpenRouterError(Exception):
    """OpenRouter did not answer, or answered with an error (network, server, key).
    Trying again later may work. Celery tries again by itself (card #24).

    status_code is the web error number (for example 400 or 500), or None
    when there was no answer at all (no internet).
    """

    def __init__(self, message, status_code=None):
        super().__init__(message)          # the normal Exception keeps the message
        self.status_code = status_code     # and we also keep the error number


class BadAnswerError(Exception):
    """OpenRouter answered, but the answer is not valid JSON.
    Asking the model once more may work. The director does that (card #11)."""


def chat_json(model, system, text, images, schema, strict=True, client=None):
    """Send text and photos to a model. Return (the JSON answer as a dict, cost in $).

    model   which AI model, for example settings.DIRECTOR_MODEL
    system  the instructions for the model (the director's prompt)
    text    the message for this order
    images  a list of photo paths (can be empty)
    schema  a JSON schema: the exact shape the answer must have
    strict  True = OpenRouter forces the exact shape (every field must be "required").
            False = the AI follows the shape, and WE check it with Pydantic.
            The director uses False (card #11).
    client  only for tests: a fake httpx client. Leave it out in real code.
    """
    # 1. Build the request body.
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": make_user_content(text, images)},
        ],
        # Ask for JSON in this shape.
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "answer", "schema": schema, "strict": strict},
        },
        # Ask OpenRouter to tell us the real cost in the answer.
        "usage": {"include": True},
    }

    # 2. Send it and get the answer.
    answer = post_to_openrouter("/chat/completions", body, CHAT_TIMEOUT, client)

    # 3. Take the model's text out of the answer, and turn it into a dict.
    content = answer["choices"][0]["message"]["content"]
    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        raise BadAnswerError("The AI answer was not valid JSON.")

    # 4. Read the real cost. If OpenRouter did not send it, count 0.
    cost = read_cost(answer)
    return result, cost


def make_user_content(text, images):
    """The user's message: first the text, then each photo as a base64 data URL."""
    content = [{"type": "text", "text": text}]
    for image_path in images:
        image_part = {"type": "image_url", "image_url": {"url": image_to_data_url(image_path)}}
        content.append(image_part)
    return content


def image_to_data_url(image_path):
    """Turn a photo file into text, so it can travel inside JSON.

    Example result: "data:image/png;base64,iVBORw0KGgo..."
    """
    # The file type, from the end of the file name.
    suffix = image_path.suffix.lower()
    if suffix == ".png":
        mime_type = "image/png"
    elif suffix == ".webp":
        mime_type = "image/webp"
    else:
        mime_type = "image/jpeg"            # .jpg, .jpeg and anything else

    file_bytes = image_path.read_bytes()
    base64_text = base64.b64encode(file_bytes).decode("ascii")
    return f"data:{mime_type};base64,{base64_text}"


def post_to_openrouter(path, body, timeout, client=None):
    """Send one POST request to OpenRouter. Return the answer as a dict.

    Stops with OpenRouterError if there is no key, no internet, or an error answer.
    """
    if not settings.OPENROUTER_API_KEY:
        raise OpenRouterError("OPENROUTER_API_KEY is empty. Put your key in the .env file.")

    headers = {"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"}

    # In real use there is no client yet, so we make one and close it at the end.
    # Tests pass in a fake client instead.
    made_here = False
    if client is None:
        client = httpx.Client()
        made_here = True

    try:
        response = client.post(API_URL + path, json=body, headers=headers, timeout=timeout)
    except httpx.HTTPError:
        # No internet, the server is down, or it took too long.
        raise OpenRouterError("The AI service did not answer. Please try again.")
    finally:
        if made_here:
            client.close()

    # 200 means "OK". Anything else is an error (for example 401 = wrong key, 500 = server broke).
    if response.status_code != 200:
        raise OpenRouterError(f"The AI service did not answer (error {response.status_code}). Please try again.",
                              status_code=response.status_code)

    return response.json()


def read_cost(answer):
    """The real cost in US dollars from OpenRouter's answer, or 0 if it is missing."""
    usage = answer.get("usage")
    if usage is None:
        return 0
    cost = usage.get("cost")
    if cost is None:
        return 0
    return float(cost)


# ===========================================================================
# Card #7: make_image()
# ===========================================================================

def make_image(model, api, prompt, references, out_path, aspect_ratio=None, client=None):
    """Ask an image model for one picture. Save it to out_path as PNG. Return the cost in $.

    model         which image model, for example settings.IMAGE_MODEL
    api           "images" (Flux, Seedream) or "chat" (Gemini), from settings.IMAGE_API
    prompt        what to draw, written by the director
    references    photos the model must look at (her product), can be empty
    out_path      where to save the PNG file
    aspect_ratio  the shape, for example "9:16" (tall) or "1:1" (square). None = model's default
    client        only for tests: a fake httpx client. Leave it out in real code.
    """
    # 1. Build the request for the right address.
    if api == "images":
        path = "/images"
        body = make_images_body(model, prompt, references, aspect_ratio)
    elif api == "chat":
        path = "/chat/completions"
        body = make_chat_image_body(model, prompt, references, aspect_ratio)
    else:
        raise ValueError(f'IMAGE_API must be "images" or "chat", not "{api}".')

    # 2. Send it. If the model refuses the shape, try once without it.
    answer = post_with_shape_fallback(path, body, client)

    # 3. Find the picture in the answer, and save it as a PNG file.
    if api == "images":
        image_source = find_image_in_images_answer(answer)
    else:
        image_source = find_image_in_chat_answer(answer)
    save_image_as_png(image_source, out_path, client)

    # 4. Return the real cost.
    return read_cost(answer)


def make_images_body(model, prompt, references, aspect_ratio):
    """The request body for POST /images (Flux, Seedream)."""
    body = {
        "model": model,
        "prompt": prompt,
        "n": 1,                              # one picture
        "response_format": "b64_json",       # send the picture as base64 text
    }
    if references:
        body["input_references"] = []
        for photo in references:
            body["input_references"].append({"type": "image_url", "image_url": {"url": image_to_data_url(photo)}})
    if aspect_ratio:
        body["aspect_ratio"] = aspect_ratio
    return body


def make_chat_image_body(model, prompt, references, aspect_ratio):
    """The request body for POST /chat/completions when we want a picture back (Gemini)."""
    body = {
        "model": model,
        "messages": [{"role": "user", "content": make_user_content(prompt, references)}],
        "modalities": ["image", "text"],     # "please answer with a picture"
        "usage": {"include": True},
    }
    if aspect_ratio:
        body["image_config"] = {"aspect_ratio": aspect_ratio}
    return body


def post_with_shape_fallback(path, body, client):
    """Send the request. Some models refuse the shape field with error 400.
    Then remove the shape and try ONE more time."""
    try:
        return post_to_openrouter(path, body, IMAGE_TIMEOUT, client)
    except OpenRouterError as error:
        has_shape = "aspect_ratio" in body or "image_config" in body
        if error.status_code != 400 or not has_shape:
            raise                            # a different problem: pass the error on

    # Try again without the shape.
    body.pop("aspect_ratio", None)           # remove it if it is there
    body.pop("image_config", None)
    return post_to_openrouter(path, body, IMAGE_TIMEOUT, client)


def find_image_in_images_answer(answer):
    """POST /images answers: {"data": [{"b64_json": "..."}]} or {"data": [{"url": "https://..."}]}."""
    items = answer.get("data") or []
    for item in items:
        if item.get("b64_json"):
            return item["b64_json"]
        if item.get("url"):
            return item["url"]
    raise BadAnswerError("The AI did not send a picture.")


def find_image_in_chat_answer(answer):
    """POST /chat/completions answers with the picture in choices[0].message.images."""
    message = answer["choices"][0]["message"]
    images = message.get("images") or []
    for image in images:
        url = image.get("image_url", {}).get("url")
        if url:
            return url
    raise BadAnswerError("The AI did not send a picture.")


def save_image_as_png(image_source, out_path, client=None):
    """Save a picture to out_path as a real PNG file.

    image_source can be 3 things:
        "https://..."                  a web link → download it
        "data:image/png;base64,iVB..." a data URL → take the part after the comma
        "iVBORw0KGgo..."               plain base64 text
    """
    if image_source.startswith("http"):
        image_bytes = download(image_source, client)
    elif image_source.startswith("data:"):
        base64_text = image_source.split(",", 1)[1]      # the part after "base64,"
        image_bytes = base64.b64decode(base64_text)
    else:
        image_bytes = base64.b64decode(image_source)

    # Models send PNG, JPEG or WebP. Open it and save it as PNG, so every file is the same type.
    picture = Image.open(io.BytesIO(image_bytes))
    picture = picture.convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)   # make the folder if it does not exist
    picture.save(out_path, "PNG")


def download(url, client=None):
    """Download a file from a web link. Return its bytes."""
    made_here = False
    if client is None:
        client = httpx.Client()
        made_here = True

    try:
        response = client.get(url, timeout=IMAGE_TIMEOUT)
    except httpx.HTTPError:
        raise OpenRouterError("Could not download the picture. Please try again.")
    finally:
        if made_here:
            client.close()

    if response.status_code != 200:
        raise OpenRouterError(f"Could not download the picture (error {response.status_code}).",
                              status_code=response.status_code)
    return response.content


# ===========================================================================
# Card #8: get_prices()
# ===========================================================================

def get_prices(client=None):
    """The price of every OpenRouter model, in US dollars per token.

    Returns a dict:  model id → {"prompt": ..., "completion": ..., "image_output": ...}

    A copy is saved in storage/prices.json. If the copy is less than 1 day old,
    we read it and do NOT download. If the download fails, we use the old copy.

    Note: image models have no simple "price per picture" in this list.
    The real cost of each picture comes from usage.cost (see make_image).
    """
    copy_path = settings.STORAGE_DIR / "prices.json"

    # 1. A fresh copy exists: use it.
    if copy_path.exists() and file_age_in_seconds(copy_path) < PRICES_MAX_AGE:
        return json.loads(copy_path.read_text())

    # 2. Otherwise download both lists. If that fails, use the old copy if we have one.
    try:
        prices = download_prices(client)
    except OpenRouterError:
        if copy_path.exists():
            return json.loads(copy_path.read_text())
        raise

    # 3. Save a copy for next time.
    copy_path.parent.mkdir(parents=True, exist_ok=True)
    copy_path.write_text(json.dumps(prices, indent=2))
    return prices


def file_age_in_seconds(path):
    """How many seconds ago the file was last changed."""
    last_changed = path.stat().st_mtime        # a time, in seconds since 1970
    return time.time() - last_changed


def download_prices(client=None):
    """Download the text model list and the image model list. Return one dict for both."""
    text_models = get_model_list("/models", client)
    image_models = get_model_list("/models?output_modalities=image", client)

    prices = {}
    for model in text_models + image_models:
        pricing = model.get("pricing") or {}
        prices[model["id"]] = {
            "prompt": to_number(pricing.get("prompt")),             # $ per input token
            "completion": to_number(pricing.get("completion")),     # $ per output token
            "image_output": to_number(pricing.get("image_output")), # $ per picture token
        }
    return prices


def get_model_list(path, client=None):
    """GET one model list from OpenRouter. It is public, so no key is needed."""
    made_here = False
    if client is None:
        client = httpx.Client()
        made_here = True

    try:
        response = client.get(API_URL + path, timeout=PRICES_TIMEOUT)
    except httpx.HTTPError:
        raise OpenRouterError("Could not download the price list. Please try again.")
    finally:
        if made_here:
            client.close()

    if response.status_code != 200:
        raise OpenRouterError(f"Could not download the price list (error {response.status_code}).",
                              status_code=response.status_code)
    return response.json()["data"]


def to_number(text):
    """OpenRouter sends prices as text, like "0.00000025". Turn it into a number. Missing = 0."""
    if text is None:
        return 0
    return float(text)
