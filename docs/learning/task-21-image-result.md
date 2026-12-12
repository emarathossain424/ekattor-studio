# Task 21 — Result maker: image and image ad

Card: `kanban-md show 21` · Date: 12 Dec 2026 · Status: done (fake-tested)

## In short

- New function `make_result()` in [app/services/result_maker.py](../../app/services/result_maker.py): makes the **final image** as **version 1, 2, 3...**
- An **image ad** gets its text (name, price, offer) drawn on top by our code (card #13). A plain **image** has no text.
- **Edits reuse the AI picture** when only the text changes. "Make the price bigger" → version 2 at **no AI cost**.
- Video results come in card #22. Until then `make_result` stops with a clear "card #22" message for videos.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/services/result_maker.py](../../app/services/result_maker.py) | changed | `make_result`, `make_image_result`, `make_picture`, `link_to_version`. **Read this first.** | 190 |
| [tests/test_result_maker.py](../../tests/test_result_maker.py) | changed | 6 new tests (15 in total) | 275 |

---

## 2. The flow, step by step

Rina's Facebook image ad (order `b7c8d9e0`). The plan is already on the order. For images, the director writes it right before, with no plan screen (D46). The worker (card #24) does that step.

```
make_result(session, order)
   │
   │ no plan?     → ValueError
   │ a video?     → card #22
   ▼
make_image_result(session, order)
   │ version = current_version + 1                          → 1
   │
   │ 1. make_picture(prompt, shape "1:1")                   progress 30%  "Making your image"
   │       references = her photo
   │       fingerprint(["picture", model, prompt, "1:1", her photo])
   │       made before? → reuse it (free)
   │       not?         → image_maker.make_image() → picture_1.png  (kind "scene_image", cost)
   │
   │ 2. the result file                                     progress 80%
   │       image ad with texts → text_drawer.draw_texts(picture, plan.texts) → result_v1.png
   │       plain image         → a copy of the picture                     → result_v1.png
   │
   │ 3. link_to_version(1, [picture, result])               (version_files, card #4)
   │    order.current_version = 1, save
   ▼
return 1
```

### Then she edits: "make the price bigger"

The worker changes the plan first (card #24: `director.apply_changes`). Only the **text size** changes. The picture prompt stays word for word the same (card #10 / #11). Then `make_result` runs again:

| Step | Version 1 | Version 2 |
|---|---|---|
| Fingerprint of the picture | `"picture", model, prompt, "1:1", photo` | **the same** (texts are not in it) |
| AI picture | made: `picture_1.png`, $0.034 | **reused**: `picture_1.png`, $0 |
| Text | size 56 | size 64 |
| Result file | `result_v1.png` | `result_v2.png` |
| `version_files` | picture_1 + result_v1 | **picture_1** + result_v2 |

A test checks this: the image model is called **once** for 2 versions, and the cost does not go up.

If instead she says "use roses instead", the prompt changes, so the fingerprint changes, and a **new** picture is made. Another test checks that.

---

## 3. The main part explained

### Why texts are NOT in the picture's fingerprint

The AI never paints text (D42). Our code draws it on top later. So text does not change the AI picture, and leaving it out of the fingerprint is what makes text edits free.

### Why every version gets its own result file

`result_v1.png` and `result_v2.png` are separate files, so she can still download version 1 after she makes version 2. The AI picture is shared. The result files are cheap copies made by our code.

### Kinds of files for an image order

| Kind | File | Made by |
|---|---|---|
| `photo` | photo_1.png | her upload |
| `scene_image` | picture_1.png | the image model (the AI picture, no text) |
| `result` | result_v1.png, result_v2.png... | our code (picture + text) |

---

## 4. Words you need

**Version**
A numbered result: 1, 2, 3... Each edit makes the next version. The old ones stay.

**`shutil.copy(a, b)`**
Copy a file. Used for a plain image: the result is the picture itself.

**`raise NotImplementedError(...)`**
"This part is not built yet." Used here for videos until card #22. It fails loudly instead of doing something wrong.

---

## 5. Try it yourself

```bash
.venv/bin/pytest tests/test_result_maker.py -v -k "image or version or reuses or picture or plan"
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_result_maker.py -q` | `6 failed, 9 passed` (expected) |
| All tests pass after | `pytest -q` | `203 passed` |

**Not tested for real yet:** with the real image model. That comes after all cards.

---

## 7. Different from the plan

1. **The AI picture of an image order is saved as kind `scene_image`** (the plan had no separate kind for it). The `result` is the finished file with text.
2. **The shape comes from her place** (`aspect_for`, card #20). A Facebook post is square.
3. **`make_picture` is its own function**, because card #22 (videos) will use it for every scene picture too.
4. Videos stop with `NotImplementedError` until card #22.

---

## 8. What you learned

1. **Versions** keep every result. Each edit adds one, and the old ones stay.
2. Keep **text out of the AI picture's fingerprint**, so text edits reuse the picture for free.
3. One `version_files` row per file used is enough to know exactly what each version is made of.

## Next card

**#22 — Result maker: videos, reuse and retry.** Standard and Pro videos from the approved preview, reusing every part that did not change.
