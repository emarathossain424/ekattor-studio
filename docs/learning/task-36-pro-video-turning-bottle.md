# Task 36 — Pro video: the bottle must not turn or change

Card: `kanban-md show 36` · Date: 12 Dec 2026 · Status: done

## In short

- After card #35, the bottle in Pro shots **turned a little and its glass pattern changed shape**.
- The fix: the **last frame is pinned** to the real picture too, made **15% closer**. The bottle is fixed at the start and the end, so it cannot turn; the camera must push in between.
- I tried 3 ideas on the same picture and 2 seeds. Only the third worked. A full Pro order (`23ec3037`) through the app also worked. Cost $0.

![The tries](task-36-tries.png)

Rows, top to bottom (seed 7, frames at 0.2, 1.5, 2.5, 3.5 and 4.9 s): **before** (card #35) · **try A** (more "no" words) · **try B** (last frame = the same picture) · **try C, the fix** (last frame = 15% closer).

---

## 1. What changed

| File | What changed | Lines |
|---|---|---|
| [app/services/video_engines/comfyui.py](../../app/services/video_engines/comfyui.py) | new `make_end_picture` and `END_ZOOM`; `make_shot` uploads 2 pictures. **Read this first.** | 210 |
| [workflows/ltx_image_to_video.json](../../workflows/ltx_image_to_video.json) | 3 new nodes (14, 15, 16), new `"{{END_IMAGE}}"`, more "no" words | 89 |
| [app/services/result_maker.py](../../app/services/result_maker.py) | `STILL_PRODUCT`: "facing the camera", "shape, colours and label stay exactly the same" | — |
| [tests/test_video.py](../../tests/test_video.py) | fake ComfyUI answers with the real file name; 1 new test (314 in total) | — |

---

## 2. The 3 tries

Same start picture (`storage/orders/17e5a75e/start_image_1.png`), same prompt, seeds 926558 and 7.

| Try | What I changed | Turns? | Pattern changes? | Moves? (change per frame) | Result |
|---|---|---|---|---|---|
| before | — | yes | yes | 4.5 (a lot) | ❌ |
| A | "rotating, spinning, changing pattern..." in the "no" list; "facing the camera" in the prompt | yes | yes | 4.7 | ❌ words are not enough |
| B | last frame pinned to **the same** picture | no | no | **0.05** (almost a still picture) | ❌ boring |
| **C** | last frame pinned to the picture **15% closer** | **no** | **no** | **1.1** (a smooth push-in) | ✅ |

"Change per frame" = how different each frame is from the one before (0 = a still picture). I measured it with FFmpeg.

---

## 3. The flow, step by step

One shot, `ComfyUIEngine.make_shot(start_image_1.png, prompt, 5, seed, shot_1.mp4, report)`:

```
1. upload_picture(start_image_1.png)        → ComfyUI name "start_image_1.png"
2. make_end_picture(start, shot_1_end.png)  448 × 768 → cut the middle 390 × 668 → stretch back to 448 × 768
3. upload_picture(shot_1_end.png)           → ComfyUI name "shot_1_end.png"
4. fill_workflow(prompt, "start_image_1.png", "shot_1_end.png", seed, 5)
5. ComfyUI:
     node 7  LTXVImgToVideo   frame 1   = start_image_1.png
     node 14 LTXVAddGuide     last frame = shot_1_end.png      (frame_idx -1)
     node 10 SamplerCustom    makes the frames in between
     node 15 LTXVCropGuides   removes the guide frame again, before decoding
6. download → shot_1.mp4 (5.04 s, 121 frames)
```

`shot_1_end.png` stays in the order's folder, so you can look at it.

---

## 4. The main part explained

### Why words did not help (try A)

The model does not "obey" sentences. Words only push it a little. The start picture pins **frame 1**; after that, the model is free, and it liked to turn the bottle.

### Why pinning the end works (try C)

| Frame | What pins it |
|---|---|
| first | the real picture |
| last | the real picture, 15% closer |
| in between | the model fills them in, between two fixed pictures |

The model can only draw a smooth way from one to the other: a **push-in**. There is no room to turn the bottle.

### Why "15% closer" and not "the same" (try B)

With the same picture at both ends, the easiest way between them is "do nothing", so the video was almost still. A closer end picture forces a camera move.

---

## 5. Words you need

**Keyframe / guide frame**
A frame you fix in advance. The model must pass through it. `LTXVAddGuide` adds one.

**`frame_idx = -1`**
Count from the end: -1 = the last frame.

**Crop (Pillow)**
`picture.crop((left, top, right, bottom))` cuts out a box of the picture.

---

## 6. Try it yourself

```bash
# The tests ($0)
.venv/bin/pytest tests/test_video.py -v -k "end_picture or placeholders or real_workflow"

# Look at an end picture next to its start picture:
open storage/orders/23ec3037/start_image_1.png storage/orders/23ec3037/shot_1_end.png
```

---

## 7. How I checked it works

| Check | How | Result |
|---|---|---|
| New tests fail first | `pytest tests/test_video.py` | 3 failed (expected) |
| All tests | `pytest -q`, exit code checked | `314 passed`, exit 0 |
| Tries A, B, C | 2 seeds each, ComfyUI, frames + FFmpeg change per frame | only C is good (section 2) |
| The real code | `ComfyUIEngine` + the real workflow file, seeds 926558 and 7 | push-in, no turning, change 1.08, biggest jump 1.75 (no jump at the end) |
| A full Pro order | order `23ec3037`, Pro 5 s, through the app | `done`, 5.04 s, same bottle, no hand |

**Not tested / limits:**
- Only **1 product** (the attar bottle) and 3 seeds. Other products may behave differently.
- The move is **always a push-in**. The director's words ("pan left") cannot change the camera move any more, because the end picture decides it.
- Pro 8 s and 10 s (2 shots) were not run again.
- I tested "bottle" and "glass pattern" in the prompt; the code now says "product" and "shape, colours and label" (general for every product). The full order used the new words.

---

## 8. Different from the plan

1. There was no card for this. I made card #36.
2. Try A and try B were dead ends. I kept A's "no" words (they do no harm) and dropped B.

---

## 9. What you learned

1. **Pin what must not change.** Fixed frames work better than words.
2. **Measure, do not only look:** "change per frame" showed that try B was a still picture.
3. **Change one thing at a time, with the same seed.** So each try shows what that one change did.

## Next card

No card on the board. Ideas: let the director choose the move (push-in, pull-out, pan) by moving the end picture's cut box.
