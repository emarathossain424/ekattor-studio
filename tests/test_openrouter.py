"""
test_openrouter.py — checks the OpenRouter client WITHOUT the real internet.

Run:  .venv/bin/pytest tests/test_openrouter.py -v

How the fake internet works:
    httpx.MockTransport(handler) is a fake server. Every request goes to our
    `handler` function instead of openrouter.ai. The handler looks at the
    request and returns a made-up answer. So the tests are free and fast.
"""
import base64
import json

import httpx
import pytest

from app.config import settings
from app.services import openrouter

# A tiny real PNG picture (1 x 1 pixel), so we can test sending a photo.
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def fake_client(handler):
    """A small helper: an httpx client that talks to our fake server."""
    return httpx.Client(transport=httpx.MockTransport(handler))


def good_answer(content, cost=0.002):
    """A small helper: what OpenRouter sends back when all is well."""
    return httpx.Response(200, json={
        "choices": [{"message": {"content": content}}],
        "usage": {"cost": cost},
    })


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    """Every test here uses a made-up key, never your real one."""
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "sk-or-test-key")


def test_chat_json_returns_parsed_answer_and_cost():
    seen = {}                                   # the handler saves the request here

    def handler(request):
        seen["request"] = request
        return good_answer('{"a": 1}', cost=0.002)

    answer, cost = openrouter.chat_json(
        model="google/gemini-3.1-flash-lite", system="Answer in JSON.", text="Hi",
        images=[], schema={"type": "object"}, client=fake_client(handler))

    assert answer == {"a": 1}                   # the JSON text became a Python dict
    assert cost == 0.002
    assert seen["request"].headers["Authorization"] == "Bearer sk-or-test-key"
    assert str(seen["request"].url) == "https://openrouter.ai/api/v1/chat/completions"


def test_chat_json_sends_model_schema_and_cost_request():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return good_answer("{}")

    schema = {"type": "object", "properties": {"x": {"type": "string"}}}
    openrouter.chat_json(model="m1", system="S", text="T", images=[], schema=schema,
                         client=fake_client(handler))

    body = seen["body"]
    assert body["model"] == "m1"
    assert body["messages"][0] == {"role": "system", "content": "S"}
    assert body["response_format"]["json_schema"]["schema"] == schema
    assert body["usage"] == {"include": True}   # asks OpenRouter to tell us the real cost


def test_chat_json_sends_photos_as_base64(tmp_path):
    photo = tmp_path / "attar.png"
    photo.write_bytes(TINY_PNG)
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return good_answer("{}")

    openrouter.chat_json(model="m1", system="S", text="Look at this", images=[photo],
                         schema={}, client=fake_client(handler))

    user_content = seen["body"]["messages"][1]["content"]
    assert user_content[0] == {"type": "text", "text": "Look at this"}
    image_url = user_content[1]["image_url"]["url"]
    assert image_url.startswith("data:image/png;base64,")


def test_cost_is_zero_when_openrouter_does_not_say():
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    answer, cost = openrouter.chat_json(model="m1", system="S", text="T", images=[],
                                        schema={}, client=fake_client(handler))
    assert cost == 0


def test_chat_json_raises_simple_error_on_500():
    def handler(request):
        return httpx.Response(500, json={"error": {"message": "server broke"}})

    with pytest.raises(openrouter.OpenRouterError) as error:
        openrouter.chat_json(model="m1", system="S", text="T", images=[], schema={},
                             client=fake_client(handler))
    assert "did not answer" in str(error.value)


def test_network_problem_raises_simple_error():
    def handler(request):
        raise httpx.ConnectError("no internet")

    with pytest.raises(openrouter.OpenRouterError):
        openrouter.chat_json(model="m1", system="S", text="T", images=[], schema={},
                             client=fake_client(handler))


def test_answer_that_is_not_json_raises_bad_answer_error():
    """The AI sometimes writes normal text instead of JSON. That is a different
    problem from a network error, so it has its own error class."""
    def handler(request):
        return good_answer("Sure! Here are your questions: ...")

    with pytest.raises(openrouter.BadAnswerError):
        openrouter.chat_json(model="m1", system="S", text="T", images=[], schema={},
                             client=fake_client(handler))


def test_missing_key_gives_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "")

    def handler(request):
        raise AssertionError("must not call the server without a key")

    with pytest.raises(openrouter.OpenRouterError) as error:
        openrouter.chat_json(model="m1", system="S", text="T", images=[], schema={},
                             client=fake_client(handler))
    assert "OPENROUTER_API_KEY" in str(error.value)


# --- Card #7: make_image() -------------------------------------------------
# OpenRouter has 2 addresses for images (decision D74):
#   api="images" → POST /images             (Flux, Seedream)
#   api="chat"   → POST /chat/completions   (Gemini)

def tiny_png_base64():
    """The tiny PNG as base64 text, the way OpenRouter sends pictures."""
    return base64.b64encode(TINY_PNG).decode("ascii")


def images_answer(cost=0.014):
    """What POST /images sends back: the picture as base64 in data[0].b64_json."""
    return httpx.Response(200, json={"data": [{"b64_json": tiny_png_base64()}],
                                     "usage": {"cost": cost}})


def chat_image_answer(cost=0.034):
    """What POST /chat/completions sends back: the picture as a data URL in message.images."""
    data_url = "data:image/png;base64," + tiny_png_base64()
    return httpx.Response(200, json={
        "choices": [{"message": {"content": "", "images": [{"image_url": {"url": data_url}}]}}],
        "usage": {"cost": cost},
    })


def test_make_image_saves_png(tmp_path):
    out_path = tmp_path / "result.png"

    def handler(request):
        return chat_image_answer(cost=0.034)

    cost = openrouter.make_image(model="google/gemini-3.1-flash-lite-image", api="chat",
                                 prompt="A perfume bottle on a gold table", references=[],
                                 out_path=out_path, client=fake_client(handler))

    assert cost == 0.034
    assert out_path.exists()
    assert out_path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"     # the first bytes of every PNG file


def test_make_image_images_api_uses_images_address(tmp_path):
    photo = tmp_path / "photo.png"
    photo.write_bytes(TINY_PNG)
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return images_answer(cost=0.014)

    cost = openrouter.make_image(model="black-forest-labs/flux-3-image-klein", api="images",
                                 prompt="Same bottle, studio light", references=[photo],
                                 out_path=tmp_path / "out.png", client=fake_client(handler))

    assert seen["url"] == "https://openrouter.ai/api/v1/images"
    assert seen["body"]["model"] == "black-forest-labs/flux-3-image-klein"
    assert seen["body"]["response_format"] == "b64_json"
    reference = seen["body"]["input_references"][0]["image_url"]["url"]
    assert reference.startswith("data:image/png;base64,")
    assert cost == 0.014
    assert (tmp_path / "out.png").exists()


def test_make_image_chat_api_asks_for_an_image(tmp_path):
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return chat_image_answer()

    openrouter.make_image(model="google/gemini-3.1-flash-lite-image", api="chat", prompt="P",
                          references=[], out_path=tmp_path / "out.png", aspect_ratio="9:16",
                          client=fake_client(handler))

    assert seen["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert seen["body"]["modalities"] == ["image", "text"]
    assert seen["body"]["image_config"] == {"aspect_ratio": "9:16"}


def test_image_sent_as_a_web_link_is_downloaded(tmp_path):
    """Some models send a link to the picture instead of the picture itself."""
    def handler(request):
        if request.url.path == "/api/v1/images":
            return httpx.Response(200, json={"data": [{"url": "https://files.example/pic.png"}]})
        return httpx.Response(200, content=TINY_PNG)     # the download of the link

    openrouter.make_image(model="m1", api="images", prompt="P", references=[],
                          out_path=tmp_path / "out.png", client=fake_client(handler))
    assert (tmp_path / "out.png").exists()


def test_refused_aspect_ratio_tries_once_without_it(tmp_path):
    """Some models refuse the aspect_ratio field with error 400. Then we try once without it."""
    bodies = []

    def handler(request):
        body = json.loads(request.content)
        bodies.append(body)
        if "aspect_ratio" in body:
            return httpx.Response(400, json={"error": {"message": "aspect_ratio not supported"}})
        return images_answer()

    openrouter.make_image(model="m1", api="images", prompt="P", references=[],
                          out_path=tmp_path / "out.png", aspect_ratio="9:16",
                          client=fake_client(handler))

    assert len(bodies) == 2                        # asked twice
    assert "aspect_ratio" in bodies[0]
    assert "aspect_ratio" not in bodies[1]


def test_no_image_in_answer_raises_bad_answer(tmp_path):
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "I cannot draw that."}}]})

    with pytest.raises(openrouter.BadAnswerError):
        openrouter.make_image(model="m1", api="chat", prompt="P", references=[],
                              out_path=tmp_path / "out.png", client=fake_client(handler))


def test_unknown_api_is_refused(tmp_path):
    with pytest.raises(ValueError):
        openrouter.make_image(model="m1", api="pictures", prompt="P", references=[],
                              out_path=tmp_path / "out.png")


def test_jpeg_answer_is_saved_as_png(tmp_path):
    """Models also send JPEG or WebP. We always save a real PNG."""
    import io
    from PIL import Image
    jpeg = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(jpeg, "JPEG")
    jpeg_base64 = base64.b64encode(jpeg.getvalue()).decode("ascii")

    def handler(request):
        return httpx.Response(200, json={"data": [{"b64_json": jpeg_base64}]})

    out_path = tmp_path / "out.png"
    openrouter.make_image(model="m1", api="images", prompt="P", references=[],
                          out_path=out_path, client=fake_client(handler))
    assert Image.open(out_path).format == "PNG"


# --- Card #8: get_prices() -------------------------------------------------
# OpenRouter lists text models at GET /models and image models at
# GET /models?output_modalities=image. Prices are US dollars per token, as text.

def price_list_server(calls):
    """A fake server for the 2 price lists. It counts every call in `calls`."""
    def handler(request):
        calls.append(str(request.url))
        if request.url.params.get("output_modalities") == "image":
            return httpx.Response(200, json={"data": [
                {"id": "black-forest-labs/flux-3-image-klein",
                 "pricing": {"prompt": "0", "completion": "0", "image_output": "0.0000019"}},
            ]})
        return httpx.Response(200, json={"data": [
            {"id": "google/gemini-3.1-flash-lite",
             "pricing": {"prompt": "0.00000025", "completion": "0.0000015"}},
        ]})
    return handler


def test_get_prices_reads_both_lists():
    calls = []
    prices = openrouter.get_prices(client=fake_client(price_list_server(calls)))

    gemini = prices["google/gemini-3.1-flash-lite"]
    assert gemini["prompt"] == 0.00000025              # the text "0.00000025" became a number
    assert gemini["completion"] == 0.0000015
    assert gemini["image_output"] == 0                 # missing → 0
    assert prices["black-forest-labs/flux-3-image-klein"]["image_output"] == 0.0000019
    assert len(calls) == 2                             # one call per list


def test_prices_are_cached_for_a_day():
    """The second call within 24 hours reads the saved copy. No new download."""
    calls = []
    client = fake_client(price_list_server(calls))

    first = openrouter.get_prices(client=client)
    second = openrouter.get_prices(client=client)

    assert first == second
    assert len(calls) == 2                             # only the first call downloaded
    assert (settings.STORAGE_DIR / "prices.json").exists()


def test_old_copy_is_downloaded_again():
    """A copy older than 24 hours is replaced with a new download."""
    import os
    import time
    calls = []
    client = fake_client(price_list_server(calls))
    openrouter.get_prices(client=client)

    # Make the saved file look 25 hours old.
    copy_path = settings.STORAGE_DIR / "prices.json"
    old_time = time.time() - 25 * 60 * 60
    os.utime(copy_path, (old_time, old_time))

    openrouter.get_prices(client=client)
    assert len(calls) == 4                             # downloaded again


def test_old_copy_is_used_when_download_fails():
    """No internet, but an old copy exists: use the old copy instead of failing."""
    import os
    import time
    openrouter.get_prices(client=fake_client(price_list_server([])))
    copy_path = settings.STORAGE_DIR / "prices.json"
    old_time = time.time() - 25 * 60 * 60
    os.utime(copy_path, (old_time, old_time))

    def broken_internet(request):
        raise httpx.ConnectError("no internet")

    prices = openrouter.get_prices(client=fake_client(broken_internet))
    assert "google/gemini-3.1-flash-lite" in prices


def test_no_copy_and_no_internet_raises_simple_error():
    def broken_internet(request):
        raise httpx.ConnectError("no internet")

    with pytest.raises(openrouter.OpenRouterError):
        openrouter.get_prices(client=fake_client(broken_internet))


def test_price_list_needs_no_key(monkeypatch):
    """The price lists are public. They work even with an empty key."""
    monkeypatch.setattr(settings, "OPENROUTER_API_KEY", "")
    prices = openrouter.get_prices(client=fake_client(price_list_server([])))
    assert "google/gemini-3.1-flash-lite" in prices


# --- Card #11: chat_json can turn strict mode off ---------------------------

def test_chat_json_can_turn_strict_off():
    """The director sends strict=False: the AI follows the shape, and Pydantic checks it."""
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return good_answer("{}")

    openrouter.chat_json(model="m1", system="S", text="T", images=[], schema={},
                         strict=False, client=fake_client(handler))
    assert seen["body"]["response_format"]["json_schema"]["strict"] is False
