# Task 22 — Result maker: videos, reuse and retry

Card: `kanban-md show 22` · Date: 12 Dec 2026 · Status: done (fake-tested, real FFmpeg)

## In short

- `make_result()` in [app/services/result_maker.py](../../app/services/result_maker.py) now makes **videos**: Standard (still scenes + camera moves) and Pro (AI moving shots).
- Every scene looks at the **approved preview first** (spec 9.2), then her photos (upgraded, or original if she asked).
- **Reuse:** "make the price bigger" on a video ad → version 2 makes **no new AI pictures**.
- **Try again:** if shot 2 fails, a retry **reuses shot 1**. No extra code was needed for this: each finished part is saved with its fingerprint at once.
- The video is **exactly the length she paid for**, for Standard (card #17) and Pro (new hard-cut join).

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/services/result_maker.py](../../app/services/result_maker.py) | changed | `make_video_result`, `make_standard_video`, `make_pro_video`, `scene_seconds`, `order_seed`; `make_picture` gets a `kind`; `link_to_version` skips doubles. **Read this first.** | 334 |
| [app/services/video_editor.py](../../app/services/video_editor.py) | changed | `join_without_fades` (hard cut, for Pro) | 269 |
| [tests/test_result_maker.py](../../tests/test_result_maker.py) | changed | 7 new tests (22 in total) | 463 |

---

## 2. The flow, step by step

### Standard 10 s Reel (order `a1b2c3d4`), after she approved the preview

```
make_result(session, order)  → a video → make_video_result()
   │ version = 1
   │
   │ 1. make_standard_video()
   │       for each plan picture (3 for 10 s):
   │           make_picture(prompt, "9:16", "scene_image")      progress 20% → 70%
   │               references = [preview_1.png (approved), upgraded_1.png]
   │               same fingerprint as before? reuse : image_maker.make_image()
   │       standard_video.animate(3 scenes, 3.33 s each, effects)  → video_v1_moving.mp4  (10.0 s)
   │
   │ 2. finishing                                                    progress 90%
   │       video ad with texts → video_editor.add_texts()   → video_v1_text.mp4
   │       music in the plan   → video_editor.add_music()   → result_v1.mp4
   │
   │ 3. delete the 2 in-between videos (the scenes stay, for reuse)
   │ 4. add_file("result"), link scenes + result to version 1, current_version = 1
   ▼
return 1
```

### Pro 10 s: 2 moving shots

```
make_pro_video()
   │ seed = order_seed(order)              the same order → the same seed → same fingerprints
   │ engine = video_engines.get_engine(VIDEO_ENGINE)     demo (free) or comfyui (AI)
   │
   │ 1. a start picture per plan picture   make_picture(..., "start_image")
   │ 2. for each shot:
   │       fingerprint(["shot", engine name, video prompt, seconds, seed, start picture])
   │       made before? → reuse it
   │       not?         → engine.make_shot(...) → shot_1.mp4 → add_file("shot") AT ONCE
   │ 3. video_editor.join_without_fades(shots)            hard cut: 5 + 5 = 10.0 s
```

### Try again after a crash (a test does exactly this)

| Run | Shot 1 | Shot 2 | Result |
|---|---|---|---|
| 1st | made, **saved at once** | ❌ the engine fails | `VideoError`, no version made |
| "Try again" | **found by fingerprint → reused** | made | version 1 ✅ |

The engine really made **2** shots in total, not 3. The fingerprint did all the work.

---

## 3. Two problems the tests found

### a) The same file linked twice

The fake image maker copies her photo, so **both** Pro start pictures looked the same. Then shot 2 had the **same fingerprint** as shot 1, and it was reused. That is correct: same picture + prompt + seed = same AI result, and reusing it saves money. But the one shot file was then linked to version 1 **twice**, and the database refused it (a file may be linked to a version only once, card #4).

**Fix:** `link_to_version` skips a file it already linked. A test checks this (`test_two_identical_parts_are_linked_once`).

### b) Tests need different pictures to test different shots

For the Pro length test and the retry test, a small fixture `distinct_pictures` makes every fake picture a different colour. Then 2 shots really are 2 different shots.

---

## 4. The main part explained

| Function | Job |
|---|---|
| `make_video_result` | the whole video: moving part → text → music → save → link |
| `make_standard_video` | scenes (reused or made) → `standard_video.animate` |
| `scene_seconds` | seconds per scene from the plan; if missing, share the length equally |
| `make_pro_video` | start pictures → shots (reused or made, saved at once) → hard-cut join |
| `order_seed` | a fixed seed from the order id: `int("a1b2c3d4", 16) % 1_000_000` |
| `join_without_fades` (video_editor) | FFmpeg `concat`: clips one after the other, no time lost |

### Why Pro uses a hard cut

| Join | 2 shots × 5 s | Why |
|---|---|---|
| with fades (Standard, card #17) | 9.5 s | the fade overlaps 0.5 s. Standard adds the time to its still clips first. |
| hard cut (Pro) | **10.0 s** ✅ | AI shots cannot be made longer afterwards, so we do not overlap them |

---

## 5. Words you need

**Seed**
A number that controls the AI's randomness. The same seed and the same inputs give the same result. We make it from the order id, so it never changes for one order.

**`int("a1b2c3d4", 16)`**
Reads text as a base-16 (hex) number. `% 1_000_000` keeps the last 6 digits. `1_000_000` is just 1000000 written with `_` to be easy to read.

**Nested function (`def report` inside `make_pro_video`)**
A small function inside another one. It can use the outer function's `order`. The video engine calls it to show progress.

**Hard cut**
One clip ends and the next starts at once, with no fade.

---

## 6. Try it yourself

```bash
# All result tests (they make real small videos with FFmpeg, about 10 seconds)
.venv/bin/pytest tests/test_result_maker.py -v
```

---

## 7. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_result_maker.py` | `6 failed, 15 passed` (expected) |
| First run | `pytest -q` | 2 failed: the double link (section 3) |
| After the fixes | `pytest -q` (150 s cap) | `210 passed in 10 s` |
| Standard 10 s | `test_video_standard_result_is_mp4` | 10 s ± 0.2, with sound, 3 scenes |
| Pro 10 s | `test_video_pro_result_is_exactly_the_paid_length` | 10 s ± 0.2, 2 start pictures |

**Not tested for real yet:** with the real image model and ComfyUI. That comes after all cards (ComfyUI: card #19).

---

## 8. Different from the plan

1. **Pro shots are joined with a hard cut** (`join_without_fades`), so the length is exact.
2. **`link_to_version` skips doubles** (section 3a).
3. **`scene_seconds`**: if the real AI plan forgets the seconds, the length is shared equally instead of making a 0-second scene.
4. **`make_picture(..., kind)`**: Pro start pictures are saved as `start_image`, as the plan's file kinds say.
5. The in-between videos (`_moving`, `_text`) are deleted. Pictures and shots stay, for reuse.

---

## 9. What you learned

1. **Save each finished part at once.** Then "Try again" reuses it for free, with no special retry code.
2. A **fixed seed** keeps fingerprints the same for an order.
3. Simple test data can hide or show problems. Make it **different on purpose** when you test "2 different things".

## Next card

**#23 — Celery app and safe step wrapper.** The background worker, and `run_step`: the one wrapper that sets `busy`, saves errors in simple words, and always clears `busy`.
