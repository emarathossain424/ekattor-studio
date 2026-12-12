# Ekattor Studio

Product photo in, ad image or video out. The customer never writes a prompt.

A seller uploads 1 product photo. An AI "director" asks her 5–6 short questions. Then the
app makes the image, or (for videos) shows a preview first and then makes the video.

**Status (12 Dec 2026):** the backend API works from start to end. The React app comes later.

---

## Start it in fake mode ($0, no AI key)

Fake mode uses fixed answers instead of the AI. It costs nothing, and you can try the whole flow.

### 1. Install once

You need a Mac with [Homebrew](https://brew.sh) and [uv](https://docs.astral.sh/uv/).

```bash
brew install postgresql@17 redis ffmpeg fribidi
brew services start postgresql@17          # the database runs in the background from now on
createdb ekattor                           # the app's database
createdb ekattor_test                      # the tests' database (tests EMPTY it)

cd ekattor-studio
uv venv .venv --python 3.12               # uv downloads Python 3.12 if it is missing
uv pip install -r requirements.txt --python .venv/bin/python
cp .env.example .env                       # the settings; fake mode is the default
```

### 2. Start

```bash
./dev.sh
```

It checks PostgreSQL and starts 4 programs in one terminal. Each log line starts with the program's name.

| Program | Name in the log | Job |
|---|---|---|
| PostgreSQL | — | the database (already running as a brew service) |
| Redis | — | the waiting line for slow jobs |
| Celery worker "ai" | `[ai]` | questions, previews, images, Standard videos (4 at once) |
| Celery worker "video" | `[video]` | Pro videos (1 at a time) |
| The API (uvicorn) | `[api]` | answers React at http://127.0.0.1:8000 |

Press **Ctrl+C** to stop them all. ComfyUI (only for Pro video) is started by hand.

### Pro video with ComfyUI (optional, $0, runs on this Mac)

ComfyUI is installed in `~/ComfyUI`, with the LTX-Video 2B distilled model (card #19).
Start it in a second terminal, then start `dev.sh` with the ComfyUI engine:

```bash
cd ~/ComfyUI && .venv/bin/python main.py --listen 127.0.0.1 --port 8188
VIDEO_ENGINE=comfyui ./dev.sh          # or put VIDEO_ENGINE=comfyui in .env
```

One 4-second shot takes about 3–4 minutes on the Mac mini M4 (16 GB).

### 3. Try it

Open **http://127.0.0.1:8000/docs**. Click a route, then **Try it out**.

1. `POST /api/orders`: photo `static/sample-attar.png`, tool `video`, category `attar`, place `meta_ad`, quality `standard`, length_seconds `10`. Copy the `id`.
2. `GET /api/orders/{id}`: wait until `status` is `waiting_answers`. Read the questions.
3. `POST /api/orders/{id}/answers`: `{"answers": {"q1": "Roses"}}` (skipped questions take their default).
4. `GET /api/orders/{id}`: wait for `waiting_preview_ok`. Open the `preview_image_url` (put `http://127.0.0.1:8000` in front).
5. `POST /api/orders/{id}/preview`: `{"ok": true}`.
6. `GET /api/orders/{id}`: wait for `done`. Open the video at `results[0].url`.

Check that everything runs: `curl http://127.0.0.1:8000/api/health`

### 4. Run the tests

```bash
DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/pytest -q
```

---

## Use the real AI (costs money)

Put your OpenRouter key in `.env` and switch the engines:

```
OPENROUTER_API_KEY=sk-or-v1-...
DIRECTOR_ENGINE=openrouter
IMAGE_ENGINE=openrouter
```

Then stop `./dev.sh` and start it again (the workers do not reload new settings by themselves).
With the test models, an image ad costs about $0.01 and a Standard 10 s video about $0.05
(measured on 12 Dec 2026, card #30). Give the key a small limit, for example $1.

---

## Where to look

| What | Where |
|---|---|
| **How the code works, for learners** | [docs/LEARNING_GUIDE.md](docs/LEARNING_GUIDE.md) |
| What each card built, step by step | [docs/learning/](docs/learning/) |
| The design | [docs/superpowers/specs/2026-12-09-generation-api-design.md](docs/superpowers/specs/2026-12-09-generation-api-design.md) |
| The build plan | [docs/superpowers/plans/2026-12-09-generation-api.md](docs/superpowers/plans/2026-12-09-generation-api.md) |
| Every decision and why | [docs/decision-log.md](docs/decision-log.md) |
| The task board | run `kanban-md tui` (cards are in `kanban/tasks/`) |
| What the product is and who it is for | [docs/PRODUCT.md](docs/PRODUCT.md) |
| Colors, fonts, components | [docs/DESIGN.md](docs/DESIGN.md) |
| The screens (Figma) | [Ekattor Studio in Figma](https://www.figma.com/design/48KBqKKolimZvuYkjLmeFC/Ekattor-Studio) |

## The old version

The first version (fixed style templates, no director) is still in git, in commit `9ae1f56`:

```bash
git show 9ae1f56:app/services/video_editor.py
```
