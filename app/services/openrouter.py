"""
openrouter.py — the ONLY file that talks to OpenRouter (the AI service).

OpenRouter is one web address that gives us many AI models (Gemini, Claude,
Flux...). We send a request over the internet and get an answer back.

This card (#6) has one job: chat_json().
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

Cards #7 and #8 add make_image() and get_prices() to this file.
"""
import base64
import json

import httpx

from app.config import settings

# The address of OpenRouter's API. Every request starts with this.
API_URL = "https://openrouter.ai/api/v1"

# How long we wait for an answer before we give up (in seconds).
CHAT_TIMEOUT = 120


class OpenRouterError(Exception):
    """OpenRouter did not answer, or answered with an error (network, server, key).
    Trying again later may work. Celery tries again by itself (card #24)."""


class BadAnswerError(Exception):
    """OpenRouter answered, but the answer is not valid JSON.
    Asking the model once more may work. The director does that (card #11)."""


def chat_json(model, system, text, images, schema, client=None):
    """Send text and photos to a model. Return (the JSON answer as a dict, cost in $).

    model   which AI model, for example settings.DIRECTOR_MODEL
    system  the instructions for the model (the director's prompt)
    text    the message for this order
    images  a list of photo paths (can be empty)
    schema  a JSON schema: the exact shape the answer must have
    client  only for tests: a fake httpx client. Leave it out in real code.
    """
    # 1. Build the request body.
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": make_user_content(text, images)},
        ],
        # Ask for JSON in exactly this shape ("strict" = no extra fields).
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "answer", "schema": schema, "strict": True},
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
        raise OpenRouterError(f"The AI service did not answer (error {response.status_code}). Please try again.")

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
