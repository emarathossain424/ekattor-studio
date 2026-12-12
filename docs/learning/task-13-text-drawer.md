# Task 13 — Text drawer (with Bangla)

Card: `kanban-md show 13` · Date: 12 Dec 2026 · Status: done

## In short

- New file [app/services/text_drawer.py](../../app/services/text_drawer.py): **our code** draws the name, price and offer on a picture. The AI never paints text (D42).
- Bangla needs **shaping** (joining letters correctly). Pillow can do it on this Mac, but only with one setting:
  ```
  DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib
  ```
- Without that setting, Bangla text **stops with a clear error**. It never draws broken Bangla quietly.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/text_drawer.py](../../app/services/text_drawer.py) | new | Fonts, shaping check, one text layer, all texts on a picture. **Read this first.** | 131 |
| [tests/test_images.py](../../tests/test_images.py) | changed | 8 new tests | 225 |
| [task-13-bangla-shaping.png](task-13-bangla-shaping.png), [task-13-text-on-photo.png](task-13-text-on-photo.png) | new | The 2 pictures in this note | — |

---

## 2. The problem: Bangla without shaping is broken

Bangla letters **join and change shape**. For example, ক + ্ + ষ becomes ক্ষ, and the sign ি is written **before** its letter but typed **after** it. A program has to "shape" the text to draw it right. Pillow does this with a part called **raqm**.

![Without shaping (top) the words break. With shaping (bottom) they are correct.](task-13-bangla-shaping.png)

| Line | Shaping | কিন্তু | ক্ষ |
|---|---|---|---|
| Top | no (`raqm` off) | ❌ broken: ি is in the wrong place, ন্ত falls apart | ❌ split into ক্ and ষ |
| Bottom | yes (`raqm` on) | ✅ | ✅ |

### Why it needs a setting on this Mac

| Thing | Status |
|---|---|
| Pillow 13 includes raqm and harfbuzz | ✅ |
| raqm also needs the library **libfribidi** | it is in Homebrew: `/opt/homebrew/lib` |
| Pillow looks for libfribidi in the normal places only | ❌ it does not look in `/opt/homebrew/lib` |
| `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` | tells the Mac "if a library is not found, also look here" → raqm works |

**Why "FALLBACK" and not `DYLD_LIBRARY_PATH`:** the fallback folder is used **only when a library is not found anywhere else**. So it cannot replace libraries other programs use. The plain `DYLD_LIBRARY_PATH` would be searched first, for every program.

**On a Linux server later** (deployment): installing `libfribidi` with the system package manager is enough. This setting is only for macOS.

---

## 3. The flow, step by step

`draw_texts(picture, plan.texts, out)` for an image ad with 2 text lines:

```
draw_texts(base.png, [TextItem("রয়্যাল আতর", "top", 52), TextItem("ঈদ অফার ৳১২০০", "bottom", 48)], out.png)
   │
   │ open the picture
   │ for each text line:
   │     text_layer(text, place, size, width, height)
   │        1. fit_font_size()  → smaller if wider than 90% of the picture
   │        2. load_font()      → Bangla? Bangla font with raqm (or TextDrawError if raqm is missing)
   │                              English? English font
   │        3. x = centred,  y = top 8% / centre / bottom 80%
   │        4. draw on a see-through layer: soft dark band → soft shadow → gold text
   │     put the layer on top of the picture (alpha_composite)
   ▼
save as PNG
```

**The result**, made with the fake image maker from card #12:

![The sample attar photo with Bangla name and offer drawn by our code](task-13-text-on-photo.png)

**Who calls it:** card #21 (image ads: `draw_texts` on the final picture) and cards #17 / #22 (videos: the same layer is put on top of the video).

---

## 4. The main part explained

| Function | Job |
|---|---|
| `is_bangla(text)` | True if any letter is in the Bangla block of Unicode (from ঀ to ৿). `৳` counts too. |
| `bangla_shaping_works()` | True if Pillow's raqm is available |
| `load_font(text, size)` | The Bangla font (with raqm) or the English font. Bangla without raqm → `TextDrawError` |
| `fit_font_size(text, size, width)` | Makes the size 4 pixels smaller until the text fits |
| `text_layer(...)` | One text line on a see-through layer |
| `draw_texts(...)` | Every text line on one picture, saved as PNG |

The fonts come from settings (`FONT_ENGLISH`, `FONT_BANGLA`, card #2): Didot for English, Bangla Sangam MN for Bangla.

---

## 5. Words you need

**Shaping**
Turning typed letters into the right drawn shapes and order. Needed for Bangla, Arabic, Hindi and others.

**Unicode block**
Every letter has a number. Bangla letters are the numbers from `ঀ` to `৿`. Python can compare letters like numbers:
```python
"ঀ" <= "ক" <= "৿"     # True
```

**RGBA and alpha**
A colour with 4 parts: red, green, blue, and **alpha** (see-through). Alpha 0 = fully see-through, 255 = solid.

**`Image.alpha_composite(bottom, top)`**
Puts a see-through layer on top of a picture.

**Environment variable for one command**
```bash
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/pytest -q
```

---

## 6. Try it yourself

```bash
# 1. Is shaping available? (False without the setting, True with it)
.venv/bin/python -W ignore -c "from app.services.text_drawer import bangla_shaping_works; print(bangla_shaping_works())"
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/python -W ignore -c "from app.services.text_drawer import bangla_shaping_works; print(bangla_shaping_works())"

# 2. Draw Bangla on the sample photo, then open it
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/python -c "
from pathlib import Path
from app.services import image_maker, text_drawer
from app.services.director_shapes import TextItem
image_maker.make_image('x', [Path('static/sample-attar.png')], Path('storage/try/base.png'), '9:16')
text_drawer.draw_texts(Path('storage/try/base.png'), [TextItem(text='ঈদ অফার ৳১২০০', place='bottom', size=48)], Path('storage/try/ad.png'))"
open storage/try/ad.png

# 3. Run all tests (always with the setting from now on)
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/pytest -q
```

---

## 7. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_images.py` | import error (expected) |
| All tests pass with the setting | `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/pytest -q` | `127 passed` |
| Without the setting, Bangla stops clearly | `.venv/bin/pytest tests/test_images.py -q` | 2 Bangla tests fail with the message about the setting (on purpose) |
| The letters are really correct | looked at the 2 pictures above | রয়্যাল, ক্ষ, কিন্তু, ৳১২০০ are correct |

---

## 8. Different from the plan

1. **The Bangla setting** (`DYLD_FALLBACK_LIBRARY_PATH`) was not in the plan. Without it, Pillow on this Mac draws broken Bangla. This was the "technical risk to test early" in D42.
2. **`video_editor.py` was not changed.** The card says so: card #17 makes that file again and uses this text drawer.
3. The old code made English text UPPERCASE and spaced its letters. I left that out to keep the code simple. Font choices come later (D56, text layers).
4. Long text gets **smaller** until it fits (`fit_font_size`). The old code did not do this.

---

## 9. What you learned

1. **Bangla needs shaping.** Always check a Bangla picture with your own eyes, not only with a test.
2. **Fail loudly, never wrongly:** without shaping, stop with a clear message instead of drawing broken letters.
3. A see-through **layer** on top of a picture keeps the text separate, so text changes later are free (D42).

## Next card

**#14 — File helpers: save, fingerprint, reuse.** Save files for an order, make a short code of how each file was made, and find a file to reuse.
