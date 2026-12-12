# Task 6 — OpenRouter: ask for JSON

Card: `kanban-md show 6` · Date: 12 Dec 2026 · Status: done

## In short

- New file [app/services/openrouter.py](../../app/services/openrouter.py): the **only** file that talks to OpenRouter (the AI service).
- One main function, `chat_json()`: send text and photos to a model, get back a **JSON answer as a Python dict**, plus the **real cost**.
- The tests use a **fake internet**, so they cost nothing and need no key.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/openrouter.py](../../app/services/openrouter.py) | new | `chat_json()` and its helpers. **Read this first.** | 156 |
| [app/services/\_\_init\_\_.py](../../app/services/__init__.py) | new, empty | Makes `services` a package (a folder you can import from) | 0 |
| [tests/test_openrouter.py](../../tests/test_openrouter.py) | new | 8 tests with a fake server | 146 |

---

## 2. The flow, step by step

Example: the director (card #11) asks Gemini for questions about Rina's attar photo.

```
chat_json(model, system, text, images=[photo_1.png], schema)
   │
   │ 1. build the body ──▶ make_user_content() ──▶ image_to_data_url(photo_1.png)
   │                                                  "data:image/png;base64,iVBOR..."
   ▼
post_to_openrouter("/chat/completions", body)
   │ 2. key empty?          → OpenRouterError("OPENROUTER_API_KEY is empty...")
   │ 3. send over the internet to https://openrouter.ai/api/v1/chat/completions
   │ 4. no internet?        → OpenRouterError("The AI service did not answer...")
   │ 5. status not 200?     → OpenRouterError("... (error 500) ...")
   ▼
answer (a dict)
   │ 6. take the text:  answer["choices"][0]["message"]["content"]  = '{"questions": [...]}'
   │ 7. json.loads(text) → a dict.  Not JSON? → BadAnswerError
   │ 8. read_cost(answer) → 0.0013  (or 0 if missing)
   ▼
return ({"questions": [...]}, 0.0013)
```

| Step | Function | Where |
|---|---|---|
| 1 | `chat_json` builds the body | [chat_json](../../app/services/openrouter.py#L81), [make_user_content](../../app/services/openrouter.py#L122), [image_to_data_url](../../app/services/openrouter.py#L131) |
| 2–5 | `post_to_openrouter` | [post_to_openrouter](../../app/services/openrouter.py#L150) |
| 6–7 | `chat_json` | [lines 111-115](../../app/services/openrouter.py#L111-L115) |
| 8 | `read_cost` | [read_cost](../../app/services/openrouter.py#L184) |

### What we send (the body)

```json
{
  "model": "google/gemini-3.1-flash-lite",
  "messages": [
    {"role": "system", "content": "You are an ad director. Answer in JSON."},
    {"role": "user", "content": [
      {"type": "text", "text": "Here is the product."},
      {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBOR..."}}
    ]}
  ],
  "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": {...}, "strict": true}},
  "usage": {"include": true}
}
```

| Part | Meaning |
|---|---|
| `system` message | The instructions: who the AI is and how to answer |
| `user` message | This order: the text, then each photo |
| `response_format` | "Answer only in JSON, in exactly this shape" |
| `usage: include` | "Tell me the real cost in the answer" |

### The 2 kinds of error

| Error | When | Who handles it | What they do |
|---|---|---|---|
| `OpenRouterError` | No key, no internet, server error (401, 500...) | Celery (card #24) | Tries again by itself, up to 2 more times |
| `BadAnswerError` | The AI answered, but with normal text instead of JSON | The director (card #11) | Asks the model once more |

Why 2 kinds: a broken internet needs a **wait**. A bad answer needs a **new question**. Different problems, different fixes.

---

## 3. Words you need

**API**
A web address that a program (not a person) talks to. You send a request, you get an answer.

**httpx**
The Python library we use to send requests over the internet.
```python
client = httpx.Client()
response = client.post("https://...", json=body, headers=headers, timeout=120)
response.status_code     # 200 = OK
response.json()          # the answer as a dict
```

**Header `Authorization: Bearer <key>`**
How OpenRouter knows the request is from you (and who pays). The key comes from `.env`.

**JSON / `json.loads`**
JSON is text that looks like a Python dict. `json.loads` turns the text into a real dict.
```python
json.loads('{"a": 1}')     # {"a": 1}
json.loads('Sure! ...')    # JSONDecodeError → we raise BadAnswerError
```

**Base64 / data URL**
A way to turn a photo (bytes) into plain text, so it fits inside JSON.
```
data:image/png;base64,iVBORw0KGgoAAAANSUhEUg...
```

**Returning 2 values (a tuple)**
```python
answer, cost = chat_json(...)    # one call, two results
```

**`try / except / finally`**
```python
try:
    response = client.post(...)       # this may fail
except httpx.HTTPError:
    raise OpenRouterError("...")       # if it failed: give a simple error instead
finally:
    client.close()                     # ALWAYS runs, failed or not
```

**Fake server (`httpx.MockTransport`)**
In the tests, requests go to our own `handler` function instead of the internet. It returns a made-up answer.
```python
def handler(request):
    return httpx.Response(200, json={"choices": [{"message": {"content": '{"a": 1}'}}]})
client = httpx.Client(transport=httpx.MockTransport(handler))
```

---

## 4. Try it yourself

```bash
# 1. Run the tests (no internet, no key needed)
.venv/bin/pytest tests/test_openrouter.py -v

# 2. See a photo turned into text
.venv/bin/python -c "
from pathlib import Path
from app.services.openrouter import image_to_data_url
print(image_to_data_url(Path('static/sample-attar.png'))[:60])"
# (if that photo is missing, use any .png you have)

# 3. OPTIONAL, COSTS ABOUT ৳0.2: one real call. Needs OPENROUTER_API_KEY in .env.
.venv/bin/python -c "
from app.services.openrouter import chat_json
schema = {'type': 'object', 'properties': {'colour': {'type': 'string'}}, 'required': ['colour'], 'additionalProperties': False}
print(chat_json('google/gemini-3.1-flash-lite', 'Answer in JSON.', 'What colour is the sky?', [], schema))"
```

---

## 5. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_openrouter.py -q` | import error (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `46 passed` |

**Not tested:** a real call to OpenRouter. There is no key in `.env` yet. Step 3 above is the first real check, and card #30 does the full real run.

---

## 6. Different from the plan

1. A second error class, **`BadAnswerError`**, for "the AI did not answer in JSON". The plan had only `OpenRouterError`. With one class, Celery would retry a bad answer 2 times with the same question, which wastes money. I added a note to card #11 so the director catches it.
2. A clear error when the key is empty, before any request is sent.
3. 3 extra tests (8 in total): the body we send, photos as base64, and a missing cost.

---

## 7. What you learned

1. **One file** talks to the outside service. If OpenRouter changes, you fix one file.
2. Turn every outside failure into **your own simple error**, so the rest of the code only needs to know 2 error names.
3. A **fake server** lets you test internet code for free, fast, and without a key.

## Next card

**#7 — OpenRouter: make an image.** You will add `make_image()` to this same file, with the 2 addresses (`/images` for Flux, `/chat/completions` for Gemini).
