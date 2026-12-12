# Task 7 — OpenRouter: make an image

Card: `kanban-md show 7` · Date: 12 Dec 2026 · Status: done

## In short

- New function `make_image()` in [app/services/openrouter.py](../../app/services/openrouter.py): ask an image model for **one picture**, save it as a **PNG file**, and return the **real cost**.
- It works with **both** OpenRouter addresses: `/images` (Flux, Seedream) and `/chat/completions` (Gemini). The setting `IMAGE_API` picks which one (card #34).
- Every picture is saved as a real PNG, even when the model sends JPEG or WebP.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/services/openrouter.py](../../app/services/openrouter.py) | changed | `make_image()` and 7 small helpers. `OpenRouterError` now keeps the error number. **Read this first.** | 333 |
| [tests/test_openrouter.py](../../tests/test_openrouter.py) | changed | 8 new tests | 290 |
| [task-06 note](task-06-openrouter-ask-for-json.md) | changed | Fixed its line links (the code moved down) | — |

---

## 2. The flow, step by step

Example: the preview image for Rina's Reel. The TEST settings say `IMAGE_MODEL=black-forest-labs/flux-3-image-klein` and `IMAGE_API=images`.

```
make_image(model, api="images", prompt, references=[photo_1.png], out_path=preview_1.png, aspect_ratio="9:16")
   │
   │ 1. which address?   api="images" → /images         make_images_body()
   │                     api="chat"   → /chat/completions make_chat_image_body()
   │                     anything else → ValueError
   ▼
post_with_shape_fallback()
   │ 2. send it                                   post_to_openrouter()
   │ 3. error 400 and we sent a shape?  → remove the shape, send ONE more time
   │    any other error                 → OpenRouterError (Celery retries later)
   ▼
answer
   │ 4. find the picture   find_image_in_images_answer()  → data[0].b64_json  (or data[0].url)
   │                       find_image_in_chat_answer()    → choices[0].message.images[0].image_url.url
   │                       no picture? → BadAnswerError
   ▼
save_image_as_png(image_source, preview_1.png)
   │ 5. "https://..."    → download()
   │    "data:...,iVB..." → take the part after the comma, decode base64
   │    "iVBORw0..."      → decode base64
   │ 6. open with Pillow → convert to RGB → save as PNG
   ▼
return read_cost(answer)      # 0.014
```

| Step | Function | Where |
|---|---|---|
| 1 | `make_image` and the 2 body builders | [make_image](../../app/services/openrouter.py#L199), [make_images_body](../../app/services/openrouter.py#L234), [make_chat_image_body](../../app/services/openrouter.py#L251) |
| 2–3 | `post_with_shape_fallback` | [post_with_shape_fallback](../../app/services/openrouter.py#L264) |
| 4 | the 2 picture finders | [find_image_in_images_answer](../../app/services/openrouter.py#L280), [find_image_in_chat_answer](../../app/services/openrouter.py#L291) |
| 5–6 | saving | [save_image_as_png](../../app/services/openrouter.py#L302), [download](../../app/services/openrouter.py#L325) |

### The 2 addresses side by side

| | `api="images"` (Flux, Seedream) | `api="chat"` (Gemini) |
|---|---|---|
| Address | `POST /images` | `POST /chat/completions` |
| Her photos go in | `input_references` | the user message, like `chat_json` |
| The shape goes in | `aspect_ratio: "9:16"` | `image_config: {"aspect_ratio": "9:16"}` |
| The picture comes back in | `data[0].b64_json` | `choices[0].message.images[0].image_url.url` |

### Why "try once without the shape" (step 3)

Some models do not accept a shape and answer **error 400** ("bad request"). Your model-lab hit this on 2 December. So:

| First answer | What we do |
|---|---|
| 400, and we sent a shape | Remove the shape, try **one** more time |
| 400, and we sent no shape | Give up: `OpenRouterError` |
| 500, no internet, wrong key | Give up: `OpenRouterError` (Celery retries later) |

To see the number, `OpenRouterError` now keeps it: `error.status_code` ([see `__init__`](../../app/services/openrouter.py#L71)).

---

## 3. Words you need

**`__init__` and `super().__init__(...)`**
`__init__` runs when a new object is made. `super().__init__(message)` lets the normal `Exception` keep the message. Then we add one more value.
```python
class OpenRouterError(Exception):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code

error = OpenRouterError("did not answer", status_code=400)
error.status_code      # 400
str(error)             # "did not answer"
```

**`raise` with nothing after it**
Inside `except`, a bare `raise` passes the **same** error on, unchanged.

**`dict.pop(key, None)`**
Remove a key if it is there. The `None` means "no error if it is missing".
```python
body.pop("aspect_ratio", None)
```

**`text.split(",", 1)[1]`**
Cut the text at the first comma and take the second part.
```python
"data:image/png;base64,iVBOR".split(",", 1)[1]    # "iVBOR"
```

**`io.BytesIO`**
Makes bytes in memory look like a file, so Pillow can open them without saving first.

**PNG signature**
Every PNG file starts with the same 8 bytes: `\x89PNG\r\n\x1a\n`. The test checks them.

---

## 4. Try it yourself

```bash
# 1. Run the tests (no internet, no key needed)
.venv/bin/pytest tests/test_openrouter.py -v

# 2. OPTIONAL, COSTS ABOUT ৳1.7: one real picture. Needs OPENROUTER_API_KEY in .env.
.venv/bin/python -c "
from pathlib import Path
from app.config import settings
from app.services.openrouter import make_image
cost = make_image(settings.IMAGE_MODEL, settings.IMAGE_API,
                  'The same perfume bottle on a gold table, warm studio light',
                  [Path('static/sample-attar.png')], Path('storage/try/preview.png'), '9:16')
print('saved storage/try/preview.png, cost', cost)"
```

---

## 5. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_openrouter.py -q` | `8 failed, 8 passed` (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `54 passed` |

**Not tested:** a real picture from OpenRouter. There is no key in `.env` yet. Step 2 above is the first real check.

---

## 6. Different from the plan

1. An extra parameter, **`aspect_ratio`**. The plan did not list it, but a Reel needs a tall picture and a Facebook post a square one.
2. `OpenRouterError` now has **`status_code`**, so the "400 → try without the shape" rule can see the error number.
3. Pictures sent as a **web link** are downloaded (`download()`). Your model-lab code also does this.
4. The plan's "copy from lab.py" was rewritten in small functions instead of one long function, so each step is easy to follow.

---

## 7. What you learned

1. **One function, two addresses:** an `if` on a setting picks the right request. The rest of the app never needs to know which model is used.
2. **Retry only what can work:** a refused shape gets one more try without it. Other errors are passed on.
3. **Normalise outputs:** whatever the model sends (PNG, JPEG, WebP, a link), we always save a PNG. Later code only handles one kind.

## Next card

**#8 — OpenRouter: price list with a 1-day copy.** You will download model prices once a day and keep a copy in a file.
