# Task 20 — Preview maker (video)

Card: `kanban-md show 20` · Date: 12 Dec 2026 · Status: done (fake-tested)

## In short

- New file [app/services/result_maker.py](../../app/services/result_maker.py) with `make_preview()`: the **video preview screen** (D46, D65).
- It is the first place where the services **work together**: the image maker (card #12), the director (#11), and the file helpers (#14).
- Her photos are upgraded **once**. A plan change makes a new preview but **reuses** the upgrades for free.
- The preview has the **shape of her place**: Reel → tall 9:16, Facebook post → square.
- Tests found a real **fingerprint bug** (section 3). It is fixed.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/result_maker.py](../../app/services/result_maker.py) | new | `make_preview`, `upgrade_photos`, `make_preview_image`, `aspect_for`. **Read this first.** | 115 |
| [app/services/files.py](../../app/services/files.py) | changed | 2 small helpers: `rows_of_kind`, `photo_rows` | — |
| [tests/test_result_maker.py](../../tests/test_result_maker.py) | new | 9 tests | 160 |

---

## 2. The flow, step by step

Rina's Reel (order `a1b2c3d4`, Standard 10 s, 2 photos). She taps **See preview**.

```
make_preview(session, order, changes=None)
   │
   │ 0. not a video?  → ValueError (images have no preview, D46)
   │
   │ 1. upgrade_photos()                          progress 10%  "Checking your photos"
   │       photo 1 → fingerprint(["upgrade", model, photo id 1, photo_1.png])
   │                 reusable? no → image_maker.upgrade_photo() → upgraded_1.png
   │                 add_file(kind "upgraded_photo", source_id = 1, cost)
   │       photo 2 → the same → upgraded_2.png
   │
   │ 2. the plan                                  progress 40%  "Planning your video"
   │       first time            → director.write_plan()
   │       she typed a change    → director.apply_changes(old plan, change)
   │       order.plan = plan.model_dump()          (a NEW dict, so it is saved)
   │
   │ 3. references = files.reference_images()     → [upgraded_1.png, upgraded_2.png]
   │    prompt = director.write_image_prompt(order, references, changes)
   │
   │ 4. make_preview_image()                      progress 70%  "Making your preview"
   │       shape = aspect_for("reel") → "9:16"
   │       fingerprint(["preview", model, prompt, "9:16", references...])
   │       reusable? no → image_maker.make_image() → preview_1.png
   │       add_file(kind "preview_image", cost, note = the change)
   │
   │ 5. progress 100%, save the order
   ▼
return the preview_image row
```

**Then she asks for a change: "use roses instead".** `make_preview(session, order, changes="use roses instead")`:

| Step | First time | After the change |
|---|---|---|
| Upgrade photo 1 and 2 | made, cost 2 × $0.01 | **reused, cost $0** |
| Plan | `write_plan` | `apply_changes` ("use roses instead" is added) |
| Preview image | `preview_1.png`, $0.02 | `preview_2.png`, $0.02 |
| Total added to `order.real_cost_usd` | $0.04 | $0.02 |

A test checks exactly these numbers (`test_costs_are_added_to_the_order`).

**What she sees next** (the API, card #27): her photos before and after the upgrade, the plan chips, the preview, and "Use my original" for each photo. If she taps "Use my original" and asks for another change, the next preview uses her **original** photo. A test checks this too.

---

## 3. The bug the tests found

The first test made 2 photos with **the same orange picture** inside. The result: only **1** upgraded photo instead of 2.

| | Fingerprint of the upgrade | What happened |
|---|---|---|
| Photo 1 | `["upgrade", model, photo_1.png]` → `5c2f...` | upgraded |
| Photo 2 | `["upgrade", model, photo_2.png]` → **`5c2f...`** (same picture inside!) | "reused" photo 1's upgrade → **no upgrade of its own** |

Why it matters: photo 2 then had no `upgraded_photo` row pointing to it (`source_id`). So the preview quietly used photo 2's **un-upgraded original**, and the "before / after" screen would miss it.

**The fix:** the fingerprint also includes **which photo** it is:

```python
code = files.fingerprint(["upgrade", settings.upgrade_model(), photo.id, photo_path])
```

Now each photo gets its own upgrade, and it is still reused the next time. Real sellers do upload the same photo twice by mistake, so this was not only a test problem.

**The lesson:** a fingerprint must contain **everything that makes the result different**, and also **everything that makes it a different job**.

---

## 4. The main part explained

### `aspect_for(place)`

| Place | Shape |
|---|---|
| reel, story, tiktok | 9:16 (tall) |
| facebook_post, meta_ad, google_ad | 1:1 (square) |
| instagram_post | 4:5 |
| cover | 16:9 (wide) |
| anything else | 1:1 |

### Every cost is counted

Each AI step returns its cost. `make_preview` adds it to `order.real_cost_usd`. Reused files add nothing. Later, you can compare this real cost with the price she paid (card #15).

---

## 5. Words you need

**Service working together (orchestration)**
One function that calls other parts in the right order. `make_preview` does no AI itself. It only calls the parts that do.

**`continue`**
Inside a loop: skip the rest of this round and go to the next item.
```python
for photo in photos:
    if already_upgraded:
        continue          # nothing to do for this photo
    ...upgrade it...
```

**`plan.model_dump()`**
Turns a Pydantic object (the Plan) into a plain dict, so it can be saved in the JSON column.

---

## 6. Try it yourself

```bash
.venv/bin/pytest tests/test_result_maker.py -v
```

The full preview runs inside the worker later (card #24). Card #28 lets you click through it in the browser.

---

## 7. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_result_maker.py` | import error (expected) |
| First run of the new code | `pytest -q` | 3 failed: only 1 upgrade for 2 photos (section 3) |
| After the fix | `pytest -q` | `197 passed` |

**Not tested for real yet:** with the real director and image model. That comes after all cards.

---

## 8. Different from the plan

1. **`aspect_for(place)`** is new. The preview should have the shape of her place.
2. **The upgrade fingerprint includes `photo.id`** (section 3).
3. **The preview image is also fingerprinted.** If nothing changed, the old preview is reused.
4. **2 small helpers in `files.py`**: `rows_of_kind` and `photo_rows`. `reference_images` now uses `photo_rows`, so the photo query lives in one place.

---

## 9. What you learned

1. One function can **orchestrate** many parts: upgrade → plan → prompt → picture → save.
2. A fingerprint must include **everything** that makes the result or the job different.
3. **Tests with simple data** (2 identical pictures) can find real bugs.

## Next card

**#21 — Result maker: image and image ad.** Make the final image as version 1, 2, 3..., and draw the text for an image ad.
