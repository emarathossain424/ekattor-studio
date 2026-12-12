# Task 12 — Image maker

Card: `kanban-md show 12` · Date: 12 Dec 2026 · Status: done (fake-tested; real AI not tested yet)

## In short

- New file [app/services/image_maker.py](../../app/services/image_maker.py) with 2 jobs:
  - `make_image()`: a new picture (final image, video preview, scene picture);
  - `upgrade_photo()`: her photo, cleaned and sharpened, with the product kept the same.
- One setting picks the engine: `IMAGE_ENGINE=fake` (free, the default) or `openrouter` (the real model).
- The real models come **only** from settings (`IMAGE_MODEL`, `IMAGE_API`, `upgrade_model()`), never from the code (D74).

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/image_maker.py](../../app/services/image_maker.py) | new | The 2 jobs and the fake engine. **Read this first.** | 101 |
| [prompts/upgrade_photo.txt](../../prompts/upgrade_photo.txt) | new | The instructions for the photo upgrade | 5 |
| [tests/test_images.py](../../tests/test_images.py) | new | 12 tests | 148 |

---

## 2. The flow, step by step

### `make_image` — the preview for Rina's Reel

```
make_image("The same bottle on a gold table...", [photo_1.png], preview_1.png, aspect_ratio="9:16")
   │
   ├── IMAGE_ENGINE == "fake"
   │      make_fake_image()
   │        1. size for "9:16" from FAKE_SIZES → (448, 768)
   │        2. open her photo → ImageOps.fit to 448 x 768 (scale, then cut the extra edges)
   │        3. save as PNG → return 0
   │
   ├── IMAGE_ENGINE == "openrouter"
   │      openrouter.make_image(model=IMAGE_MODEL, api=IMAGE_API, ...)    (card #7)
   │        → the real picture, return the real cost (for example 0.014)
   │
   └── anything else → ValueError
```

### `upgrade_photo` — her photo, cleaned

```
upgrade_photo(photo_1.png, upgraded_1.png)
   │
   ├── fake       → copy_as_png(): the same photo, saved as PNG, cost 0
   │
   └── openrouter → prompt = prompts/upgrade_photo.txt
                    model  = settings.upgrade_model()   (UPGRADE_MODEL, or IMAGE_MODEL if empty)
                    api    = settings.upgrade_api()
                    shape  = None (keep the shape of her photo)
                    → openrouter.make_image(...)
```

**Who calls these (card #20, the preview maker):**

| Step in the order | Function | Saved as (card #4 `files` table) |
|---|---|---|
| Upgrade each photo | `upgrade_photo()` | `upgraded_photo` |
| Make the preview | `make_image(..., "9:16")` | `preview_image` |
| Make the scenes (card #22) | `make_image(...)` | `scene_image` |

---

## 3. The main part explained

### The fake sizes

| Shape | Size | Used for |
|---|---|---|
| `9:16` | 448 × 768 (the video size from settings) | Reel, Story, video preview |
| `1:1` | 768 × 768 | Facebook post |
| `4:5` | 640 × 800 | Instagram post |
| `16:9` | 768 × 432 | cover photo |
| anything else | 448 × 768 | — |

### Why `ImageOps.fit` and not a plain resize

| Way | What happens to a tall bottle photo made square |
|---|---|
| `picture.resize((768, 768))` | stretched: the bottle looks fat |
| `ImageOps.fit(picture, (768, 768))` | scaled, then the top and bottom edges are cut: the bottle keeps its shape |

### The upgrade prompt (D47)

The prompt file says: keep the product **exactly** as it is (colour, shape, label, ripeness, texture), and only improve the light, focus and background. A test checks that the word "exactly" reaches the model.

---

## 4. Words you need

**Pillow (`PIL`)**
The Python library for pictures.
```python
from PIL import Image
picture = Image.open("photo.jpg").convert("RGB")   # open, and use normal colours
picture.save("out.png", "PNG")
picture.size                                        # (width, height)
picture.getpixel((10, 10))                          # the colour of one pixel: (255, 0, 0) = red
```

**`dict.get(key, other)`**
Gets a value, or `other` if the key is missing.
```python
FAKE_SIZES.get("3:7", FAKE_SIZES["9:16"])    # (448, 768)
```

**JPEG vs PNG**
JPEG makes files small by changing colours a little. PNG keeps every colour exactly. This is why every result in this project is saved as PNG.

---

## 5. Try it yourself

```bash
# Make a fake preview from the sample photo, then open it
.venv/bin/python -c "
from pathlib import Path
from app.services import image_maker
image_maker.make_image('any prompt', [Path('static/sample-attar.png')], Path('storage/try/preview.png'), '9:16')
image_maker.make_image('any prompt', [Path('static/sample-attar.png')], Path('storage/try/post.png'), '1:1')
print('saved storage/try/preview.png and post.png')"
open storage/try/preview.png storage/try/post.png

.venv/bin/pytest tests/test_images.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_images.py -q` | import error (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `119 passed` |

**One test was wrong at first:** it saved a blue test photo as JPEG, and JPEG turned blue `(0, 0, 255)` into `(0, 0, 254)`. I changed that test photo to PNG, and added a separate test that a JPEG photo is saved as PNG.

**Not tested for real yet (on purpose):** no real OpenRouter picture. The real tests come after all cards are done. Then check that the upgrade really keeps the label and colour.

---

## 7. Different from the plan

1. `make_image` has an **`aspect_ratio`** setting (default `9:16`). The plan's fake always made the video size, but a Facebook post is square.
2. The upgrade instructions are a **prompt file** (`prompts/upgrade_photo.txt`), like the director's, so you can improve them without touching Python.
3. The fake uses `ImageOps.fit` (keeps the shape) instead of a plain resize.

---

## 8. What you learned

1. **One setting, two engines:** a few `if`s pick fake or real, and the rest of the app never knows which one ran.
2. **Never hard-code a model:** the code reads it from settings, so you change models in `.env`.
3. **Keep the shape:** `ImageOps.fit` scales and cuts, instead of stretching.

## Next card

**#13 — Text drawer (with Bangla).** Our code draws the name, price and offer on the picture, with a Bangla font that does not break the letters.
