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
