# Task 19 — ComfyUI and the real LTX-Video workflow

Card: `kanban-md show 19` · Date: 12 Dec 2026 · Status: done

## In short

- ComfyUI was **already installed** in `~/ComfyUI` (someone set it up earlier today), with the **LTX-Video 2B distilled 0.9.8** model and the **T5** text reader. I did not install anything new.
- I wrote the **real workflow** [workflows/ltx_image_to_video.json](../../workflows/ltx_image_to_video.json) with our placeholders. It uses only ComfyUI's **built-in** nodes, so no extra node pack is needed.
- The card's test works: one **4-second shot** from `static/sample-attar.png` in 3 min 36 s. A full **Pro 5 s order** through our app also reached `done`. Cost $0 (it runs on this Mac).

---

## 1. What changed

| File | What changed | Lines |
|---|---|---|
| [workflows/ltx_image_to_video.json](../../workflows/ltx_image_to_video.json) | the real workflow (13 nodes). **Read this first.** | 73 |
| [tests/test_video.py](../../tests/test_video.py) | the node numbers of the real file; 1 new test: every placeholder once, only built-in nodes | — |
| [README.md](../../README.md) | how to start ComfyUI for Pro video | — |

No Python code changed. The engine from card #18 worked with the real file as it was.

---

## 2. The flow, step by step

### Inside the workflow: one shot

```
 1 CheckpointLoaderSimple  ltxv-2b-0.9.8-distilled  ──▶ MODEL, VAE
 2 CLIPLoader              t5xxl_fp8 (type ltxv)    ──▶ CLIP (the text reader)
 3 CLIPTextEncode          "{{PROMPT}}"             ──┐
 4 CLIPTextEncode          "blurry, warped..."  (no) ──┤
 5 LTXVConditioning        frame rate 24            ◀─┘
 6 LoadImage               "{{IMAGE}}"  (the start picture)
 7 LTXVImgToVideo          width {{WIDTH}}, height {{HEIGHT}}, length {{FRAMES}}  ──▶ an empty video that starts from the picture
 8 LTXVScheduler           8 steps
 9 KSamplerSelect          euler
10 SamplerCustom           seed {{SEED}}, cfg 1     ──▶ the video, as numbers
11 VAEDecode                                         ──▶ 97 pictures
12 CreateVideo             24 fps
13 SaveVideo               format auto = mp4        ──▶ output/ekattor/shot_00001_.mp4
```

Our code (card #18, `ComfyUIEngine.make_shot`) fills the 6 placeholders, sends it with `POST /prompt`, waits, and downloads the mp4.

### The test shot (the card's "Done when")

| Value | |
|---|---|
| Start picture | `static/sample-attar.png` |
| Prompt | "The camera slowly pushes in on the perfume bottle, soft light moves across the gold cap, the bottle stays still" |
| Seed, seconds | 42, 4 → 97 frames |
| Time | **3 min 36 s** (the first time also loads the model) |
| Result | 4.04 s, H.264, 448×768, 24 fps. The bottle keeps its gold cap and hexagon pattern; the camera moves closer. |

### A full Pro 5 s order through the app (order `17e5a75e`)

`VIDEO_ENGINE=comfyui DIRECTOR_ENGINE=fake IMAGE_ENGINE=fake ./dev.sh`, then upload → answers → preview → Generate.

| Step | Result |
|---|---|
| The job went to the **"video"** worker line (1 at a time) | yes: `[video] Task app.worker.make_result_task ... received` |
| Time for the video | 5 min 32 s |
| Result | 5.04 s, picture + sound, "Rose Attar" drawn on it; paid 33 of 33 |
| **Problem** | the AI **added a hand** that lifts the bottle cap |

---

## 3. The main part explained

### Why "built-in nodes only"

The card's note said to save with `VHS_VideoCombine` (from the "Video Helper Suite" node pack). That pack is **not installed**. ComfyUI 0.48 has its own `CreateVideo` + `SaveVideo` nodes that write mp4. Our `find_video_file` (card #18) finds the mp4 under any output name, so it worked without a change.

### Why 8 steps and cfg 1

The model is **distilled**: it was trained to make a good video in very few steps. 8 steps are enough. `cfg 1` means "do not push extra hard towards the prompt": distilled models are made for this.

### `_meta` in the file

Each node has a `"_meta": {"title": ...}` with a simple name. ComfyUI ignores it. It is there so you can read the file.

---

## 4. Words you need

**Workflow**
A graph of steps (nodes) in ComfyUI. Each node takes inputs from other nodes: `["2", 0]` means "output 0 of node 2".

**Checkpoint**
One big file with a trained model. Here: `ltxv-2b-0.9.8-distilled.safetensors` (5.9 GB, 2 billion numbers).

**Latent**
The video as small "compressed numbers". The model works on these; `VAEDecode` turns them into pictures.

**Seed**
A number for the random start. Same seed + same inputs = the same video.

---

## 5. Try it yourself

```bash
# 1. Start ComfyUI (terminal 1)
cd ~/ComfyUI && .venv/bin/python main.py --listen 127.0.0.1 --port 8188

# 2. Open http://127.0.0.1:8188 to see ComfyUI's editor.
#    Drag workflows/ltx_image_to_video.json into it? No: it is the "API" format with
#    placeholders, so the editor cannot open it. Read it in VS Code instead.

# 3. A Pro order through the app (terminal 2), $0:
VIDEO_ENGINE=comfyui DIRECTOR_ENGINE=fake IMAGE_ENGINE=fake ./dev.sh
```

---

## 6. How I checked it works

| Check | How | Result |
|---|---|---|
| The nodes exist | `GET /object_info` on ComfyUI | all 12 node types found |
| One 4 s shot | `ComfyUIEngine().make_shot(...)` from a small script | 4.04 s mp4, 97 frames, 448×768 |
| A full Pro order | the steps in section 2 | `done`, 5.04 s, paid 33 of 33 |
| Tests | `pytest -q`, exit code checked | `312 passed`, exit 0 |

**Not tested / still open:**
- **The AI added a hand** in the Pro order. Next steps to try: add "hands, people, fingers, opening the cap" to the "no" list (node 4), and make the director's shot prompts say "the bottle stays closed, nothing touches it".
- Pro with the **real** director and image AI.
- Pro 8 s and 10 s (2 shots each, so about 7–11 minutes).
- What happens if the Mac runs out of memory while ComfyUI and other programs run.

---

## 7. Different from the plan

1. **Nothing was installed by me.** ComfyUI, the model and the T5 file were already there.
2. **No `VHS_VideoCombine`.** The built-in `SaveVideo` writes the mp4.
3. **I wrote the workflow file by hand**, not with "Export (API)" in the editor. I checked every node and input against ComfyUI's own list (`/object_info`), and the real run proves it works.
4. I stopped ComfyUI after the tests. Start it again with the command in section 5.

---

## 8. What you learned

1. **ComfyUI is a server.** Our Python only sends JSON and downloads the mp4; it does not run the AI itself.
2. **A workflow is a graph** saved as JSON; placeholders let our code fill in each shot.
3. **A real run shows what a fake cannot**: the code worked, but the AI added a hand.

## Next card

All cards on the board are done. Next steps: fix the "hand" problem, and the open points from card #30.
