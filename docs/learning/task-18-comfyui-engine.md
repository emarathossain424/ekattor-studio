# Task 18 — ComfyUI video engine (code)

Card: `kanban-md show 18` · Date: 12 Dec 2026 · Status: done (fake-tested; real ComfyUI not tested yet)

## In short

- New file [app/services/video_engines/comfyui.py](../../app/services/video_engines/comfyui.py): the engine for **real AI video on this Mac**. It sends the start picture and the prompt to **ComfyUI**, waits, and downloads the .mp4.
- It follows the same shape as the demo engine (card #16): `make_shot(...)`. So switching is one setting: `VIDEO_ENGINE=comfyui`.
- New file [workflows/ltx_image_to_video.json](../../workflows/ltx_image_to_video.json): a **placeholder** workflow. Card #19 (your manual step) replaces it with the real one.
- All tests use a **fake ComfyUI**. No ComfyUI and no GPU are needed yet.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/video_engines/comfyui.py](../../app/services/video_engines/comfyui.py) | new | `ComfyUIEngine` and 3 helpers. **Read this first.** | 180 |
| [workflows/ltx_image_to_video.json](../../workflows/ltx_image_to_video.json) | new | placeholder workflow with `{{PLACEHOLDERS}}` | 8 |
| [app/services/video_engines/\_\_init\_\_.py](../../app/services/video_engines/__init__.py) | changed | `get_engine("comfyui")` | — |
| [tests/test_video.py](../../tests/test_video.py) | changed | 12 new tests with a fake ComfyUI | 365 |

---

## 2. The flow, step by step

ComfyUI is a program that runs AI models from a **workflow** (a graph of steps, saved as JSON). It runs as a small **web server** on this Mac (`http://127.0.0.1:8188`). Our code only talks to it over HTTP.

One 4-second shot of Rina's Pro video:

```
ComfyUIEngine().make_shot(start_1.png, "slow push in", 4, 42, shot_1.mp4, report)
   │
   │ 1. check_running()     GET  /system_stats            not running? → "Video maker is not running..."
   │ 2. upload_picture()    POST /upload/image            → ComfyUI names it "start_1.png"
   │ 3. fill_workflow()     read workflows/ltx_image_to_video.json, fill the placeholders:
   │        "{{PROMPT}}" → "slow push in"      "{{IMAGE}}" → "start_1.png"
   │        {{SEED}} → 42   {{FRAMES}} → 97   {{WIDTH}} → 448   {{HEIGHT}} → 768
   │ 4. queue()             POST /prompt                  → prompt_id "abc123"
   │ 5. wait_until_done()   GET  /history/abc123          every 3 s:
   │                              {}            → not ready, ask again
   │                              {"abc123": …} → done: find the .mp4 in its outputs
   │                              more than 15 minutes → "took too long"
   │ 6. download()          GET  /view?filename=LTX_00001.mp4  → save to shot_1.mp4
   ▼
return 4 × LOCAL_VIDEO_COST_PER_SECOND     (4 × $0.01 = $0.04, a setting)
```

| Step | Method or function |
|---|---|
| 1 | `ComfyUIEngine.check_running` |
| 2 | `ComfyUIEngine.upload_picture` |
| 3 | `fill_workflow` (and `frames_for`) |
| 4 | `ComfyUIEngine.queue` |
| 5 | `ComfyUIEngine.wait_until_done` (and `find_video_file`) |
| 6 | `ComfyUIEngine.download` |

---

## 3. The main part explained

### Placeholders in the workflow file

When you export a workflow from ComfyUI, it is JSON. We replace 6 values with placeholders:

| Placeholder | Written | Becomes |
|---|---|---|
| `"{{PROMPT}}"` | **with** quotes (it is text) | `"slow push in"` |
| `"{{IMAGE}}"` | **with** quotes (it is text) | `"start_1.png"` |
| `{{SEED}}` | **without** quotes (a number) | `42` |
| `{{FRAMES}}` | without quotes | `97` |
| `{{WIDTH}}`, `{{HEIGHT}}` | without quotes | `448`, `768` |

**Why `json.dumps` for text:** a prompt can contain quotes, like `light on the "gold" cap`. Pasting that in directly would break the JSON. `json.dumps` writes it safely: `"light on the \"gold\" cap"`. A test checks this.

### Why 97 frames for 4 seconds

LTX-Video needs a number of frames like **8 × n + 1**. `frames_for(4)`: 4 × 24 = 96 → 96 ÷ 8 = 12 → 12 × 8 + 1 = **97**. For 5 s: **121**.

### Waiting with a time limit

```python
started = time.monotonic()
while True:
    ...ask /history...
    if done: return ...
    if time.monotonic() - started > SHOT_TIME_LIMIT: raise VideoError(...)
    time.sleep(POLL_SECONDS)
```

`time.monotonic()` is a clock that only counts up, so changing the Mac's time cannot break the limit. The tests set `POLL_SECONDS = 0`, so they do not really wait.

### Every way it can fail has a simple message

| Problem | Message |
|---|---|
| ComfyUI not running, or stopped in the middle | "Video maker is not running. Start ComfyUI, then try again." |
| ComfyUI refused the job | "...did not accept the job. Check the workflow file." |
| The job failed inside ComfyUI | "The AI video failed in the video maker. Please try again." |
| More than 15 minutes | "The AI video took too long (more than 15 minutes)." |
| No .mp4 in the result | "...did not send an mp4 video. Set the workflow's save step to mp4." |
| Workflow file missing | "The workflow file ... is missing in the workflows folder." |

---

## 4. Words you need

**HTTP server (local)**
A program that answers web requests, here on your own Mac. ComfyUI is one, at `127.0.0.1:8188`.

**Polling**
Asking again and again ("is it done?") with a pause between. Simple, and fine for one job at a time.

**Multipart upload (`files=...`)**
How a file is sent in a web request, like a form with a file field.
```python
client.post(url, files={"image": ("start_1.png", picture_file, "image/png")})
```

**`params=...`**
Adds `?filename=...&subfolder=...` to the address.

**`json.dumps(text)`**
Turns Python text into JSON text, with quotes, and makes any quotes inside it safe.

---

## 5. Try it yourself

```bash
# The tests (fake ComfyUI)
.venv/bin/pytest tests/test_video.py -v -k comfyui

# See the filled workflow for a 4-second shot (no ComfyUI needed)
.venv/bin/python -c "
from app.services.video_engines.comfyui import fill_workflow
import json
print(json.dumps(fill_workflow('slow push in', 'start_1.png', 42, 4), indent=2))"

# LATER, after card #19 (ComfyUI installed and running):
#   VIDEO_ENGINE=comfyui in .env, then make one shot from static/sample-attar.png
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_video.py` | import error (expected) |
| All tests pass after | `pytest -q` (100 s cap) | `188 passed in 6 s` |

**Not tested for real yet:** ComfyUI is not installed (card #19). The real check, after card #19: one 4-second shot from the sample photo. It takes about 2 minutes on this Mac.

---

## 7. Different from the plan

1. **One `httpx.HTTPError` catch** turns any lost connection (at any step) into "Video maker is not running". The plan only checked step 1.
2. **`find_video_file`** looks in `videos`, `gifs` and `images`, because different ComfyUI save steps use different names. It insists on .mp4.
3. **The placeholder workflow has a `_note`**, removed before sending.
4. **`frames_for`** is its own small function, so it can be tested alone.
5. I wrote the placeholder rules on card #19, so your real workflow matches the code.

---

## 8. What you learned

1. Talk to another program **over HTTP**: check it, send, start, ask until done, download.
2. **Wait with a time limit**, using a clock that only counts up.
3. Fill a JSON template safely: **`json.dumps` for text**, plain numbers for numbers.

## Next card

**#19 — MANUAL: install ComfyUI and export the LTX workflow** (your step), or skip it for now and go to **#20 — Preview maker (video)**. Nothing before card #22 needs ComfyUI, because the demo engine works the same way.
