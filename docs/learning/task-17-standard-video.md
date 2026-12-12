# Task 17 — Standard video with FFmpeg effects

Card: `kanban-md show 17` · Date: 12 Dec 2026 · Status: done

## In short

- New file [app/services/standard_video.py](../../app/services/standard_video.py): `animate()` turns 2–3 still scene pictures into **one Standard video**. Each scene gets a camera move (zoom or pan), and the scenes fade softly into each other.
- New file [app/services/video_editor.py](../../app/services/video_editor.py): the **one place for all FFmpeg work**: safe running, one moving clip, joining, text on top, music.
- [demo.py](../../app/services/video_engines/demo.py) now uses the same clip maker, so the zoom code exists only once.
- The video is **exactly the length she paid for** (10 s is 10.000 s), even with fades.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/video_editor.py](../../app/services/video_editor.py) | new | 7 FFmpeg helpers. **Read this first.** | 237 |
| [app/services/standard_video.py](../../app/services/standard_video.py) | new | `animate()` | 49 |
| [app/services/video_engines/demo.py](../../app/services/video_engines/demo.py) | changed | now 1 line of work: `make_moving_clip(..., "zoom_in", ...)` | 21 |
| [tests/test_video.py](../../tests/test_video.py) | changed | 9 new tests (16 in total) | 209 |
| [task-17-frame-at-5s.png](task-17-frame-at-5s.png) | new | a frame from a real sample video | — |

`run_ffmpeg` and `check_picture` **moved** from `demo.py` to `video_editor.py`, so every FFmpeg command follows the safety rules from card #16.

---

## 2. The flow, step by step

Rina's Standard 10 s Reel: 3 scene pictures from the plan.

```
animate([scene_1, scene_2, scene_3], [3.33, 3.33, 3.33], ["zoom_in", "pan_left", "zoom_out"], standard.mp4)
   │
   │ 1. one moving clip per picture         video_editor.make_moving_clip()
   │       scene_1 → clip_1  3.83 s  zoom_in     (3.33 + 0.5 for the fade)
   │       scene_2 → clip_2  3.83 s  pan_left    (3.33 + 0.5 for the fade)
   │       scene_3 → clip_3  3.33 s  zoom_out    (the last clip: no fade after it)
   │
   │ 2. join with soft fades                 video_editor.join()
   │       clip_1 ──fade 0.5 s──▶ clip_2 ──fade 0.5 s──▶ clip_3
   │       total = 3.83 + 3.83 + 3.33 − 0.5 × 2 = 10.0 s
   │
   │ 3. delete the 3 helper clips
   ▼
return 10.0
```

Then card #22 adds the rest:

```
add_texts(standard.mp4, plan.texts, with_text.mp4)   ← ads only: name, price, offer (text_drawer, card #13)
add_music(with_text.mp4, 10, final.mp4)              ← background music
```

**The result**, made from the sample attar photo with the fake image maker. This is the frame at 5 seconds, in the "pan_left" scene:

![A frame at 5 seconds: the attar bottle, a little closer, with the Bangla offer at the bottom](task-17-frame-at-5s.png)

`ffprobe` says: 448 × 768, a video track and a sound track, **10.000000 seconds**.

---

## 3. Why every clip but the last is longer

A fade makes 2 clips **overlap**. Without a fix, 3 clips of 3.33 s give:

| | Clip seconds | Minus fades | Video |
|---|---|---|---|
| Without the fix | 3.33 + 3.33 + 3.33 = 10 | − 0.5 × 2 | **9 s** ❌ she paid for 10 |
| With the fix | 3.83 + 3.83 + 3.33 = 11 | − 0.5 × 2 | **10 s** ✅ |

A test checks this: `test_standard_video_is_exactly_the_paid_length`.

---

## 4. The main part explained

### The 4 camera moves (`camera_move`)

FFmpeg's `zoompan` filter has 3 settings for every frame: **z** (how close), **x** and **y** (where the camera looks). `on` is the frame number (0, 1, 2, ...).

| Effect | z (closeness) | x (left–right) | Looks like |
|---|---|---|---|
| `zoom_in` | 1.00 → 1.10 | middle | camera moves closer |
| `zoom_out` | 1.10 → 1.00 | middle | camera moves back |
| `pan_left` | 1.10 | right → left | camera slides left |
| `pan_right` | 1.10 | left → right | camera slides right |
| anything else | same as `zoom_in` | | a safe default |

### `join`: the fade chain

FFmpeg's filter text for 3 clips, built in a loop:

```
[0:v]settb=AVTB,fps=24,format=yuv420p[c0];
[1:v]settb=AVTB,fps=24,format=yuv420p[c1];
[2:v]settb=AVTB,fps=24,format=yuv420p[c2];
[c0][c1]xfade=transition=fade:duration=0.5:offset=3.33[x1];
[x1][c2]xfade=transition=fade:duration=0.5:offset=6.66[x2]
```

| Part | Meaning |
|---|---|
| `[0:v]` | the video of input 0 (the first clip) |
| `[c0]`, `[x1]` | names we give to results, so the next step can use them |
| `settb, fps, format` | make every clip the same speed and timing, so fades line up |
| `xfade ... offset=3.33` | start fading clip 0 into clip 1 at 3.33 s |
| `;` | between steps |

### `add_texts` and `add_music`

| Function | How |
|---|---|
| `add_texts` | `text_drawer` draws all lines on ONE see-through picture; FFmpeg `overlay` puts it on every frame |
| `add_music` | FFmpeg makes a soft sound from sine waves (`aevalsrc`), then joins it to the video. A placeholder until real music files. |

---

## 5. Words you need

**FFmpeg filter**
A step that changes video or sound. Filters are chained with commas (`scale,crop,zoompan`). Complex ones with many inputs use `-filter_complex`.

**Fade (`xfade`)**
One clip slowly turns into the next. Here: 0.5 seconds.

**`-c:v copy`**
Keep the video as it is (fast, no quality loss). Used when only the sound changes.

**`-map`**
Which tracks go into the output. `-map 0:v -map 1:a` = the video from input 0, the sound from input 1. `0:a?` = the sound from input 0, **if** there is one.

**`shutil.copy(a, b)`**
Copy a file. Used when there is only 1 clip, or no texts.

**`Path.unlink()`**
Delete a file.

---

## 6. Try it yourself

```bash
# A 10-second Standard video from the sample photo, with Bangla text and music
.venv/bin/python -c "
from pathlib import Path
from app.services import image_maker, standard_video, video_editor
from app.services.director_shapes import TextItem
folder = Path('storage/try')
for n in [1, 2, 3]:
    image_maker.make_image('x', [Path('static/sample-attar.png')], folder / f'scene_{n}.png', '9:16')
scenes = [folder / 'scene_1.png', folder / 'scene_2.png', folder / 'scene_3.png']
total = standard_video.animate(scenes, [10/3, 10/3, 10/3], ['zoom_in', 'pan_left', 'zoom_out'], folder / 'v.mp4')
video_editor.add_texts(folder / 'v.mp4', [TextItem(text='ঈদ অফার ৳১২০০', place='bottom', size=48)], folder / 't.mp4')
video_editor.add_music(folder / 't.mp4', total, folder / 'final.mp4')
print('made storage/try/final.mp4,', total, 'seconds')"
open storage/try/final.mp4

.venv/bin/pytest tests/test_video.py -v
```

---

## 7. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_video.py` | import error (expected) |
| All tests pass after | `pytest -q` (with a 100 s cap, after card #16's hang) | `176 passed in 5 s` |
| Scenes in the right order | `test_scenes_appear_in_order` | red frame at 0.2 s, blue at 2.8 s |
| A real sample video | the commands in section 6 | 10.000 s, 448 × 768, video + sound, Bangla correct (picture above) |

---

## 8. Different from the plan

1. **`video_editor.py` holds every FFmpeg helper**, and `demo.py` now uses `make_moving_clip`. The plan had a separate zoom in each file. One place means one set of safety rules.
2. **The fade fix** (section 3), so the length is exact. The plan did not mention it.
3. **`add_texts`** is new: the old code drew text per shot inside `join`. Now text is one layer over the whole video, drawn by `text_drawer` (card #13). That is simpler, and keeps text separate (D42).
4. **The helper clips are deleted** after joining.
5. Music is still the **sine-wave placeholder** from the old code. Real music files come later.

---

## 9. What you learned

1. Build long FFmpeg commands as **Python lists**, one idea per line, with a comment.
2. **Fades overlap**: add the fade time to the clips, or the video gets shorter.
3. Keep **one place** for a kind of work (here FFmpeg), so every call follows the same rules.

## Next card

**#18 — ComfyUI video engine (code).** An engine that sends the start picture to ComfyUI on this Mac and downloads the AI video. It is tested with a fake ComfyUI.
