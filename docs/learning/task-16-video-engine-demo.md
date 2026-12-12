# Task 16 — Video engine shape + demo engine

Card: `kanban-md show 16` · Date: 12 Dec 2026 · Status: done

> **Moved in card #17:** `run_ffmpeg`, `check_picture` and the zoom code now live in `app/services/video_editor.py` (the one place for FFmpeg). `demo.py` calls `video_editor.make_moving_clip(..., "zoom_in", ...)`. See the task-17 note.

## In short

- New folder [app/services/video_engines/](../../app/services/video_engines/): the engines that turn **one start picture** into **one moving shot** (.mp4).
- [base.py](../../app/services/video_engines/base.py): the **shape** every engine follows: one method, `make_shot(...)`.
- [demo.py](../../app/services/video_engines/demo.py): a free **demo engine**. A slow zoom made with **FFmpeg**, no AI, about 1 second.
- `get_engine("demo")` picks the engine from the setting `VIDEO_ENGINE`. Card #18 adds `"comfyui"`.
- Two safety rules, learned the hard way during this card: **never wait for the keyboard**, and **a time limit** on FFmpeg.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/video_engines/base.py](../../app/services/video_engines/base.py) | new | The shape (`VideoEngine`) and `VideoError`. **Read this first.** | 39 |
| [app/services/video_engines/demo.py](../../app/services/video_engines/demo.py) | new | `DemoEngine`, `check_picture`, `run_ffmpeg` | 84 |
| [app/services/video_engines/\_\_init\_\_.py](../../app/services/video_engines/__init__.py) | new | `get_engine(name)` | 21 |
| [tests/test_video.py](../../tests/test_video.py) | new | 7 tests, using the real FFmpeg | 104 |

---

## 2. The flow, step by step

One shot of Rina's Pro video, made with the demo engine:

```
engine = video_engines.get_engine(settings.VIDEO_ENGINE)       # "demo" → DemoEngine()
cost = engine.make_shot(start_image=start_1.png, prompt="slow push in", seconds=5,
                        seed=42, out_path=shot_1.mp4, report=report)
   │
   │ 1. report("Making a demo shot", 0)
   │ 2. check_picture(start_1.png)   → broken? VideoError at once
   │ 3. build the FFmpeg command:
   │       -loop 1 -i start_1.png                  use the picture again and again
   │       scale + crop to 448 x 768               fill the video size
   │       zoompan from 1.00 to 1.08               the slow zoom
   │       -frames:v 120                           5 s × 24 = 120 pictures, then stop
   │ 4. run_ffmpeg(command)          → stops after 120 s at most; error → VideoError
   │ 5. report("Demo shot ready", 100)
   ▼
return 0     (the demo is free)
```

| Step | Function | File |
|---|---|---|
| Pick the engine | `get_engine` | `video_engines/__init__.py` |
| Make the shot | `DemoEngine.make_shot` | `demo.py` |
| Check the picture | `check_picture` | `demo.py` |
| Run FFmpeg safely | `run_ffmpeg` | `demo.py` |

**Who calls it:** card #22 (the result maker) calls `make_shot` once per shot of a Pro video. With `VIDEO_ENGINE=demo`, the whole Pro flow runs for free.

---

## 3. What went wrong while building it (and the fixes)

The first test run **never finished**. I looked at the running programs:

```
ffmpeg -nostdin -y -v error -loop 1 -i .../broken.png ...     (running for 1:32)
```

| Problem | Why | Fix |
|---|---|---|
| The broken-picture test hung forever | With `-loop 1`, FFmpeg tries to read the broken file **again and again**. It never fails, so it never stops. | `check_picture()` opens the file with Pillow **first**. Broken → a clear `VideoError` at once. |
| A worker could hang the same way on any FFmpeg problem | No time limit | `run_ffmpeg` gives FFmpeg at most **120 seconds** (`FFMPEG_TIME_LIMIT`), then `VideoError`. A test checks this with a program that sleeps 5 s and a 1 s limit. |
| FFmpeg can wait for a key press when it runs in the background | FFmpeg listens to the keyboard (stdin) | `-nostdin` and `stdin=subprocess.DEVNULL`: FFmpeg has no keyboard to wait for. |

The lesson: **a program you start from Python must always be able to end.** Give it no keyboard, and give it a time limit.

---

## 4. The main part explained

### The shape: `VideoEngine` (base.py)

```python
class VideoEngine(Protocol):
    def make_shot(self, start_image, prompt, seconds, seed, out_path, report):
        ...
```

A **Protocol** is a written promise: "every engine has a `make_shot` with these inputs". `DemoEngine` does **not** inherit from it. Having the same method is enough. The rest of the app just calls `engine.make_shot(...)` and never asks which engine it is.

| Engine | Card | `make_shot` does | Cost |
|---|---|---|---|
| `DemoEngine` | #16 | FFmpeg slow zoom | $0 |
| `ComfyUIEngine` | #18 | real AI video on this Mac | ~$0 (Mac power) |
| an OpenRouter engine | later | Grok Imagine video | ~$0.032 per second |

### `report`: a function passed in

```python
def remember(text, progress):
    print(text, progress)

engine.make_shot(..., report=remember)      # the engine calls remember("Making a demo shot", 0)
```

Card #22 will pass a function that saves the progress on the order, so React can show a progress bar.

---

## 5. Words you need

**FFmpeg**
A free program that makes and edits videos. We run it like a terminal command.

**`subprocess.run([...])`**
Runs another program from Python. Each word of the command is one item in a list.
```python
result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True,
                        stdin=subprocess.DEVNULL, timeout=120)
result.returncode     # 0 = it worked
result.stderr         # its error text
```

**`stdin`**
A program's keyboard input. `subprocess.DEVNULL` means "no keyboard at all".

**`timeout` / `subprocess.TimeoutExpired`**
Stop the program after this many seconds. Python then raises `TimeoutExpired`, and we turn it into a `VideoError`.

**`Protocol`**
A shape that classes follow by having the same methods (no inheritance needed).

**`picture.verify()`**
Pillow reads the file and checks it is a real picture, without loading it fully.

---

## 6. Try it yourself

```bash
# Make a 3-second demo shot from the sample photo, then play it
.venv/bin/python -c "
from pathlib import Path
from app.services import video_engines
def report(text, progress):
    print(progress, '%', text)
engine = video_engines.get_engine('demo')
engine.make_shot(Path('static/sample-attar.png'), 'ignored', 3, 1, Path('storage/try/shot.mp4'), report)"
open storage/try/shot.mp4

.venv/bin/pytest tests/test_video.py -v
```

---

## 7. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_video.py` | import error (expected) |
| First full run | `pytest -q` | **hung** (see section 3) |
| FFmpeg alone with `-nostdin` | the demo command with a 15 s limit | finished, exit 0 |
| Found the stuck program | `ps` | FFmpeg looping on `broken.png` |
| All tests pass after the fixes | `pytest -q` | `167 passed in 6 s` |
| Shot size and length | `ffprobe` in the tests | 448 × 768, about 1 s |

---

## 8. Different from the plan

1. **`check_picture()` and a 120-second time limit** were not in the plan. Both came from the hang in section 3.
2. **`-nostdin` / `stdin=DEVNULL`**: an extra safety rule for every FFmpeg run.
3. `get_engine` knows only `"demo"` for now. Card #18 adds `"comfyui"`.
4. `run_ffmpeg` lives in `demo.py` for now. Card #17 makes `video_editor.py`, and it may move there so all FFmpeg calls share it.

---

## 9. What you learned

1. A **Protocol** lets many engines look the same from outside, so they are easy to swap.
2. A program started from Python must **always end**: no keyboard, and a time limit.
3. When a test hangs, **look at what is running** (`ps`) before guessing.

## Next card

**#17 — Standard video with FFmpeg effects.** Turn 2–3 scene pictures into a video with zoom and pan, then join them, with music.
