# Task 34 — Model settings per job

Card: `kanban-md show 34` · Date: 12 Dec 2026 · Status: done

## In short

- Every AI model is now a **setting**, one for each job: director, image, photo upgrade and video.
- You change a model in **`.env`**. You never change Python code for it.
- `.env.example` has a **TEST** block (cheapest models) and a **PRODUCTION** block, so switching is quick.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/config.py](../../app/config.py) | changed | 5 new settings and 2 small helper methods. **Read this first.** | 113 |
| [.env.example](../../.env.example) | changed | TEST and PRODUCTION model blocks, `COMFYUI_WORKFLOW` | 66 |
| [tests/test_config.py](../../tests/test_config.py) | changed | 5 new tests | 92 |

---

## 2. The main part explained

### The model settings ([app/config.py:44-61](../../app/config.py#L44-L61))

| Setting | Job | Default (TEST model) |
|---|---|---|
| `DIRECTOR_MODEL` | Reads the photo, asks the questions, writes the plan and the prompts | `google/gemini-3.1-flash-lite` |
| `IMAGE_MODEL` | Final image, video preview, scene pictures | `black-forest-labs/flux-3-image-klein` |
| `IMAGE_API` | Which OpenRouter address the image model uses | `images` |
| `UPGRADE_MODEL` | Photo upgrade (clean and sharpen her photo) | empty = use `IMAGE_MODEL` |
| `UPGRADE_API` | Address for the upgrade model | empty = use `IMAGE_API` |
| `VIDEO_MODEL` | A future OpenRouter video model (Grok) | empty |
| `COMFYUI_WORKFLOW` | Which workflow file ComfyUI runs | `ltx_image_to_video.json` |

**Why `IMAGE_API` exists:** OpenRouter has 2 addresses for making images.

| Value | Address | Models |
|---|---|---|
| `images` | `POST /api/v1/images` | Flux, Seedream |
| `chat` | `POST /api/v1/chat/completions` | Gemini |

If you send Flux to the chat address, OpenRouter answers `404`. Your model-lab run on 2 December hit exactly this error. So when you change `IMAGE_MODEL`, check `IMAGE_API` too.

**Important:** the defaults still cost **$0**. `DIRECTOR_ENGINE` and `IMAGE_ENGINE` are still `fake`, so the model names are not used yet. They are used only when you set an engine to `openrouter`.

### The 2 helper methods ([app/config.py:102-109](../../app/config.py#L102-L109))

```python
def upgrade_model(self) -> str:
    return self.UPGRADE_MODEL or self.IMAGE_MODEL
```

`a or b` means: use `a`, but if `a` is empty, use `b`. So the upgrade uses its own model only when you set one. Card #12 (image maker) will call `settings.upgrade_model()`.

### Switching from TEST to PRODUCTION

In your `.env`:

```
# TEST block
# DIRECTOR_MODEL=google/gemini-3.1-flash-lite      ← add # in front
...
# PRODUCTION block
DIRECTOR_MODEL=google/gemini-3.8-flash             ← remove the #
...
```

Then restart the API server **and** the Celery workers. Settings are read once, when the program starts.

---

## 3. Words you need

**`Literal`**
A type that allows only some exact values.
```python
IMAGE_API: Literal["images", "chat"] = "images"
# IMAGE_API=image   → the app stops at once with a clear error (typo caught)
```

**`a or b`**
Gives `a` if `a` has a value, otherwise `b`.
```python
"" or "flux"        # "flux"
"gemini" or "flux"  # "gemini"
```

**Method**
A function that belongs to a class. It uses `self` to read the object's own values.
```python
settings.upgrade_model()
```

---

## 4. Try it yourself

```bash
# 1. See the TEST models (the defaults)
.venv/bin/python -c "from app.config import settings; print(settings.DIRECTOR_MODEL, settings.IMAGE_MODEL, settings.IMAGE_API)"

# 2. Change a model for one command only
IMAGE_MODEL=google/gemini-3.1-flash-lite-image IMAGE_API=chat \
  .venv/bin/python -c "from app.config import settings; print(settings.IMAGE_MODEL, settings.upgrade_model())"
# the upgrade follows the image model, because UPGRADE_MODEL is empty

# 3. See a typo caught
IMAGE_API=image .venv/bin/python -c "from app.config import settings"
# ValidationError: Input should be 'images' or 'chat'

# 4. Run the tests
.venv/bin/pytest tests/test_config.py -v
```

---

## 5. How I checked it works

| Check | Command | Result |
|---|---|---|
| New tests fail before the code | `.venv/bin/pytest tests/test_config.py -q` | `5 failed, 5 passed` (expected) |
| All tests pass after | `.venv/bin/pytest -v` | `16 passed` |
| `.env.example` loads without errors | `Settings(_env_file='.env.example')` | TEST models loaded, upgrade falls back to Flux |

**Not tested:** a real OpenRouter call with these models. That comes in cards #6, #7 and #30.

---

## 6. Different from the plan

1. The plan had empty defaults for `DIRECTOR_MODEL` and `IMAGE_MODEL`. I set them to the **TEST models**, so a new `.env` works without filling them in. The engines are still `fake`, so this costs nothing.
2. `IMAGE_API` and `UPGRADE_API` use `Literal`, so a typo stops the app at once. This needed one extra test (`test_wrong_image_api_is_refused`).
3. One more extra test: `test_upgrade_can_use_its_own_model`.

---

## 7. What you learned

1. **Settings keep choices out of the code.** Changing a model is a `.env` change and a restart.
2. **`Literal`** limits a setting to a few exact values and catches typos early.
3. **`a or b`** is a short way to say "use `a`, or fall back to `b`".

## Next card

**#32 — Order table: new upload screen fields.** You will add the new fields to the Order table and make the dev database again.
