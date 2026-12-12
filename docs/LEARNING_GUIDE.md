# Ekattor Studio — Learning Guide

This guide explains the whole backend in simple words. Use it to learn **Python**, **FastAPI**,
**Celery**, **PostgreSQL** and how to use **AI models** from code.

**The project in one sentence:** a seller uploads a product photo, answers a few questions, and the
app makes an ad image or a short video.

Updated 12 Dec 2026 (card #31), for the new code. Each card also has its own note in
[docs/learning/](learning/), with more detail and real examples.

---

## Contents

1. [What the project does (customer view)](#1-what-the-project-does-customer-view)
2. [Words you need to know](#2-words-you-need-to-know)
3. [The folders and files](#3-the-folders-and-files)
4. [Start the project on your Mac](#4-start-the-project-on-your-mac)
5. [The big picture (code view)](#5-the-big-picture-code-view)
6. [Follow one video order, step by step](#6-follow-one-video-order-step-by-step)
7. [Each file, and what it teaches you](#7-each-file-and-what-it-teaches-you)
8. [FastAPI lessons from this project](#8-fastapi-lessons-from-this-project)
9. [AI lessons from this project](#9-ai-lessons-from-this-project)
10. [A learning plan with small exercises](#10-a-learning-plan-with-small-exercises)
11. [Known limits](#11-known-limits)

---

## 1. What the project does (customer view)

The customer is a small online seller, for example Rina, who sells attar. There is no React app yet,
so today you play Rina in the `/docs` page.

| Step | What Rina does | API route | Credits taken |
|---|---|---|---|
| 1 | Picks Image or Video, uploads 1 photo, picks a place (Reel, Meta ad...), for video also Standard/Pro and 5/8/10 s. Sees the total price once. Taps **Next**. | `POST /api/orders` | 1 |
| 2 | Answers the director's 5–6 questions (chips, yes/no, short text). Maybe uploads 1 more photo the director asked for (video only). | `POST /api/orders/{id}/photos`, then `/answers` | image: 10 · video: 2 |
| 3 | **Video only:** sees the preview: her photos made better ("upgraded"), the plan in words, and 1 preview picture. Taps **Generate**, or types a change. | `POST /api/orders/{id}/preview` | the rest (a change costs extra) |
| 4 | Gets the image or video. Can type a change ("Change with AI"). | `POST /api/orders/{id}/edits` | extra |
| — | If something failed: **Try again** (free). | `POST /api/orders/{id}/retry` | 0 |

She **never writes an AI prompt**. A prompt is the text instruction we give to the AI. The director writes it.

Prices: `GET /api/prices`. Example: a Standard 10 s video costs 18 credits = 1 + 2 + 15.

---

## 2. Words you need to know

| Word | Simple meaning |
|---|---|
| **API** | Web addresses a program (here: React) calls to get data or start work. |
| **Route** | One address in the API, for example `POST /api/orders`. |
| **JSON** | A text format for data. Looks like a Python dict: `{"id": "a1b2c3d4", "status": "done"}`. |
| **FastAPI** | The Python library that runs our API. |
| **Uvicorn** | The program that runs the FastAPI app and listens for requests. |
| **Pydantic** | Checks the shape of data. `class Plan(BaseModel)` = "a plan must have these fields". |
| **PostgreSQL** | The database. It keeps orders and files safe when programs restart. |
| **SQLModel** | Python classes that are also database tables (`class Order(SQLModel, table=True)`). |
| **Celery** | Runs slow jobs in the background, in a separate program called a **worker**. |
| **Redis** | Holds the waiting lines (**queues**) of jobs for Celery. |
| **Order** | One customer request: one image or one video. Has an id like `54a42085`. |
| **Status** | The step an order is in: `asking`, `waiting_answers`, `making_preview`, `waiting_preview_ok`, `making_result`, `done`. |
| **Director** | The AI that asks the questions and writes the plan and the prompts. |
| **Plan** | The director's recipe: pictures (with prompts), shots, texts, music. |
| **Engine** | Who does a job: `fake` (fixed answers, $0) or `openrouter` (real AI). For video: `demo` or `comfyui`. |
| **OpenRouter** | One website that gives access to many AI models with one key. |
| **ComfyUI** | A program on this Mac that runs an AI video model (for Pro video). |
| **FFmpeg** | A command-line program that makes, joins and changes videos. |
| **Credit** | What the customer pays with. 1 credit = $0.008 today. |
| **Fingerprint** | A short code made from "what went in" (prompt, photo, model). Same code = we can reuse the old file for free. |

---

## 3. The folders and files

```
ekattor-studio/
├── dev.sh                    ← starts Redis, the 2 workers and the API (card #28)
├── .env                      ← your settings and secret key (NOT in git; copy .env.example)
├── requirements.txt          ← the Python libraries
├── app/                      ← ALL the Python code (about 3,900 lines)
│   ├── main.py               ← builds the FastAPI app
│   ├── config.py             ← all settings, read from .env
│   ├── db.py                 ← the database connection
│   ├── models.py             ← the 3 tables: Order, File, VersionFile
│   ├── schemas.py            ← the JSON shapes React sends and gets
│   ├── order_flow.py         ← the order statuses, and which action is allowed when
│   ├── worker.py             ← Celery: the 3 background jobs, and run_step (the safe wrapper)
│   ├── routes/
│   │   └── orders.py         ← every API route  ★ start reading here
│   └── services/             ← the real work
│       ├── director.py           ← the AI director's 4 jobs
│       ├── director_shapes.py    ← the shapes (Question, Plan) and the rules that check the AI
│       ├── fake_ai.py            ← the fake director (fixed answers, $0)
│       ├── fallback_questions.py ← hand-made questions when the AI fails
│       ├── openrouter.py         ← talks to OpenRouter (text and images), reads the real cost
│       ├── image_maker.py        ← makes or upgrades a picture (fake or real)
│       ├── result_maker.py       ← makes the preview and the final image or video
│       ├── standard_video.py     ← Standard video: pictures + camera moves
│       ├── video_editor.py       ← FFmpeg: moving clips, join, text, music
│       ├── text_drawer.py        ← draws English and Bangla text on pictures
│       ├── files.py              ← where files go, fingerprints, reuse
│       ├── estimator.py          ← the price list and order totals
│       └── video_engines/        ← Pro video: demo.py (FFmpeg) and comfyui.py (AI)
├── prompts/                  ← the director's instructions, as plain text files
├── workflows/                ← the ComfyUI workflow file for Pro video
├── tests/                    ← 290 tests (pytest)
├── static/sample-attar.png   ← a sample photo to try
└── storage/orders/<id>/      ← each order's photos, previews and results
```

---

## 4. Start the project on your Mac

The full install steps are in [README.md](../README.md). In short:

```bash
./dev.sh                                   # start everything; Ctrl+C stops everything
curl http://127.0.0.1:8000/api/health      # {"redis":true,"comfyui":false,"openrouter_key":false}
```

Then open **http://127.0.0.1:8000/docs** and try the routes.

### Fake or real

The engines are settings in `.env`:

| Setting | `fake` / `demo` ($0) | real |
|---|---|---|
| `DIRECTOR_ENGINE` | `fake`: fixed questions and plans | `openrouter`: the `DIRECTOR_MODEL` |
| `IMAGE_ENGINE` | `fake`: a copy of her photo | `openrouter`: the `IMAGE_MODEL` |
| `VIDEO_ENGINE` (Pro only) | `demo`: FFmpeg zoom | `comfyui`: AI video on this Mac |

After you change `.env`, stop `./dev.sh` (Ctrl+C) and start it again. The workers read the settings only when they start.

### Reading the logs

All programs write into the same terminal. The name in front tells you who wrote it:

```
[api] INFO:     127.0.0.1:59371 - "POST /api/orders HTTP/1.1" 202 Accepted
[ai] Task app.worker.ask_questions_task[e9634cee...] received
[ai] HTTP Request: POST https://openrouter.ai/api/v1/chat/completions "HTTP/1.1 200 OK"
[ai] Task app.worker.ask_questions_task[e9634cee...] succeeded in 13.36s: None
```

---

## 5. The big picture (code view)

There are **3 kinds of programs** that work at the same time:

1. **The API** answers React at once. It never waits for slow work.
2. **The workers** do the slow work (AI calls, FFmpeg).
3. **The database and Redis** connect them: the order is saved in PostgreSQL, and the job waits in Redis.

```
 React (or /docs)          API (uvicorn)                 Redis            Worker (Celery)
 ────────────────          ─────────────                 ─────            ───────────────
 POST /api/orders  ──▶  routes/orders.py
                        1. check her choices
                        2. save the Order (PostgreSQL)
                        3. save her photo (storage/)
                        4. send the job  ─────────────▶  "ai" line ─────▶  ask_questions_task
 ◀── 202 {"status": "asking"} at once                                      run_step:
                                                                             director.ask_questions
                                                                             save questions
                                                                             status = waiting_answers
 GET /api/orders/{id} (every 1–2 s)
 ◀── {"status": "waiting_answers", "questions": [...]}
```

**Why this design?** Writing questions takes about 10 seconds, and a video about 1 minute. A web
request should not wait that long. So the API answers at once, and React asks again and again:
"Is it ready?" This is called **polling**.

**Why 2 worker lines?** The "ai" line does 4 jobs at once (most time is waiting for OpenRouter).
The "video" line does 1 at a time, because a Pro video uses the whole Mac GPU.

---

## 6. Follow one video order, step by step

A real example: order `54a42085`, a Standard 10 s video ad for "Rose Attar" (card #30, real AI).

```
asking ──▶ waiting_answers ──▶ making_preview ──▶ waiting_preview_ok ──▶ making_result ──▶ done
   ▲              │                   ▲                    │                   ▲
 Next          answers            (worker)             Generate            (worker)
```

### Step 1 — Next: the order is made

File: [app/routes/orders.py](../app/routes/orders.py), function `create_order`

1. `read_photo` and `check_choices`: a bad choice → error 422 with simple words.
2. A new `Order` with `total_credits = 18` and `paid_credits = 1`.
3. `save_photo`: `storage/orders/54a42085/photo_1.png`, and a row in the `File` table.
4. `send_job(... worker.ask_questions_task ...)`: the job goes into Redis. Answer 202 at once.

### Step 2 — The worker writes the questions

File: [app/worker.py](../app/worker.py), `ask_questions_task` → `run_step` → `ask_questions_work`

- `run_step` sets `busy = true`, runs the work, saves the next status, and **always** sets `busy = false` at the end, even after an error. An error becomes simple words in `order.error`.
- `director.ask_questions` ([app/services/director.py](../app/services/director.py)) sends the prompt file `prompts/ask_questions.txt` and her photo to the AI.
- The AI's answer is checked: `clean_questions`, `fill_missing_defaults`, `check_questions` ([director_shapes.py](../app/services/director_shapes.py)). Bad twice → the hand-made questions in `fallback_questions.py`.
- The real cost is added to `order.real_cost_usd`. Status → `waiting_answers`.

### Step 3 — She answers

File: [app/routes/orders.py](../app/routes/orders.py), function `send_answers`

`check_step` makes sure the order is in `waiting_answers` and not busy (otherwise 409). Her answers
are saved, 2 credits are taken, and `preview_task` is sent.

### Step 4 — The worker makes the preview

File: [app/services/result_maker.py](../app/services/result_maker.py), function `make_preview`

1. `upgrade_photos`: each photo made better by the image AI → `upgraded_15.png`.
2. `director.write_plan`: the plan. `check_plan` makes sure a 10 s Standard video has 3 pictures; `fix_scene_seconds` makes them add up to 10 s.
3. `director.write_image_prompt`, then `make_preview_image` → `preview_1.png`.

Status → `waiting_preview_ok`. React shows the upgraded photos, `plan_text` and the preview picture.

### Step 5 — Generate

File: [app/routes/orders.py](../app/routes/orders.py), function `decide_preview`

`{"ok": true}` → the rest of the credits (15), and `make_result_task` is sent.
`{"ok": false, "changes": "use roses"}` → 2 extra credits, and a new preview.

### Step 6 — The worker makes the video

File: [app/services/result_maker.py](../app/services/result_maker.py), function `make_video_result`

| # | What happens | Function | File made |
|---|---|---|---|
| 1 | One AI picture per scene (a picture made before with the same fingerprint is reused) | `make_standard_video` → `make_picture` | `scene_image` files |
| 2 | Each picture becomes a moving clip; the clips are joined with fades | `standard_video.animate` → `video_editor` | `video_v1_moving.mp4` |
| 3 | Name and price drawn on top (ads only) | `video_editor.add_texts` (uses `text_drawer`) | `video_v1_text.mp4` |
| 4 | Music | `video_editor.add_music` | **`result_v1.mp4`** |

Every AI picture is saved with its **fingerprint** at once. If step 3 fails, "Try again" reuses
the pictures for free. Status → `done`. The video is at `/files/orders/54a42085/result_v1.mp4`.

---

## 7. Each file, and what it teaches you

| File | Lines | What it does | What you can learn from it |
|---|---|---|---|
| [app/config.py](../app/config.py) | 113 | All settings | `pydantic-settings`: read `.env` into a class |
| [app/models.py](../app/models.py) | 147 | The 3 tables | SQLModel tables, JSON columns, default values |
| [app/order_flow.py](../app/order_flow.py) | 87 | The order statuses | A "state machine": a dict of allowed actions |
| [app/routes/orders.py](../app/routes/orders.py) | 416 | Every API route | Forms, file upload, JSON bodies, `HTTPException`, `Depends` |
| [app/worker.py](../app/worker.py) | 263 | Background jobs | Celery tasks, `try/except/finally`, retry after a network error |
| [app/services/director.py](../app/services/director.py) | 214 | The AI director | Asking an AI for JSON, checking it, asking again |
| [app/services/director_shapes.py](../app/services/director_shapes.py) | 271 | Shapes and rules | Pydantic models, `Literal`, rule functions that return True/False |
| [app/services/openrouter.py](../app/services/openrouter.py) | 431 | Talks to OpenRouter | `httpx`, base64 images, reading the real cost, a 1-day price cache |
| [app/services/result_maker.py](../app/services/result_maker.py) | 334 | Preview and result | Splitting a big job into small functions; reusing finished parts |
| [app/services/files.py](../app/services/files.py) | 155 | Files and fingerprints | `pathlib`, `hashlib` (fingerprints) |
| [app/services/video_editor.py](../app/services/video_editor.py) | 269 | FFmpeg | `subprocess.run()` to call other programs |
| [app/services/text_drawer.py](../app/services/text_drawer.py) | 131 | Text on pictures | Pillow: fonts, layers, Bangla shaping |
| [app/services/estimator.py](../app/services/estimator.py) | 124 | Prices | Simple math with a dict as a price list |

### Python ideas you will meet

| Idea | Where | Example |
|---|---|---|
| **f-string** | `files.py` | `f"result_v{version}.mp4"` |
| **Pydantic model** | `director_shapes.py` | `class Plan(BaseModel): plan_text: str` |
| **`Literal`** (only these words are allowed) | `director_shapes.py` | `type: Literal["choice", "multi", "yesno", "text", "photo"]` |
| **`try / except / finally`** | `worker.py`, `run_step` | `finally:` runs always, so `busy` is always cleared |
| **raising your own error** | `director.py` | `raise DirectorError("... Please try again.")` |
| **a function passed as a value** | `worker.py` | `run_step(order_id, ask_questions_work, "Preparing your questions")` |
| **`with` (context manager)** | `db.py`, tests | closes the database session for you |
| **Path `/`** | `files.py` | `order_dir(order.id) / "photo_1.png"` |

---

## 8. FastAPI lessons from this project

All routes are in [app/routes/orders.py](../app/routes/orders.py). The app is built in [app/main.py](../app/main.py).

### 8.1 A route is a normal function with a decorator

```python
@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: str, session=Depends(get_session)):
    ...
```

`{order_id}` in the address becomes the `order_id` argument. `response_model=OrderOut` checks the
answer and shows its shape on `/docs`.

### 8.2 Three ways to get input

| Kind | Example in the code | Used by |
|---|---|---|
| **Path** (part of the address) | `order_id: str` | every `/orders/{order_id}/...` route |
| **Form + file** | `photo: UploadFile = File(...)`, `tool: str = Form("")` | `POST /api/orders` |
| **JSON body** | `body: AnswersIn` | `/answers`, `/preview`, `/edits` |

### 8.3 `Depends`: get the database session

`session=Depends(get_session)` asks FastAPI to open a database session for this request, and to
close it after. Tests swap `get_session` for one that uses the test database.

### 8.4 Errors with simple words

| Code | Meaning | Example |
|---|---|---|
| 404 | not found | a wrong order id |
| 409 | not now | answers sent while the order is still busy |
| 422 | wrong input | `Pick 5, 8 or 10 seconds.` |
| 202 | accepted, work goes on in the background | `POST /api/orders` |

### 8.5 Files and CORS

`app.mount("/files", StaticFiles(...))` lets the browser download `storage/` files.
`CORSMiddleware` lets the React app (another address, `http://localhost:5173`) call the API.

### 8.6 The `/docs` page

Open http://127.0.0.1:8000/docs. Click a route, then **Try it out**. This is the fastest way to learn the API.

---

## 9. AI lessons from this project

This project does **not train** an AI. It **uses** AI models through OpenRouter (and ComfyUI for
Pro video). There is no PyTorch code in `app/` any more: ComfyUI runs the video model.

### 9.1 Ask for JSON, then check it

```
prompts/write_plan.txt  ──▶  openrouter.chat_json  ──▶  JSON  ──▶  Plan.model_validate  ──▶  check_plan
 (the instructions)          (photo + instructions)               (the shape)              (the rules)
```

### 9.2 Never fully trust the answer

The first real run (card #30) showed that a cheap model breaks rules the prompt clearly gives:

| The AI did | Our code does |
|---|---|
| no default for some questions | `fill_missing_defaults`: the first option |
| `"default: "` inside the options | `clean_questions` drops it |
| 1 picture for a 10 s video | `check_plan` → ask once more |
| seconds that do not add up | `fix_scene_seconds` shares them equally |

**Rule:** fix small mistakes in code; ask again for big ones; after 2 bad answers, use a safe fallback or a clear error.

### 9.3 Fakes for tests

Every test uses fakes (`fake_ai.py`, a fake `chat_json`). So 290 tests run in about 15 seconds
and cost $0. Real runs are done by hand, on purpose (card #30).

### 9.4 Know the real cost

OpenRouter sends the real cost of each call (`read_cost` in `openrouter.py`). It is added up in
`order.real_cost_usd`. Compare it with the price list after every model change.

### 9.5 Where to learn PyTorch next

This project does not teach tensors, building models or training. A good next step: the official
"Learn the Basics" tutorial at https://pytorch.org/tutorials/beginner/basics/intro.html

---

## 10. A learning plan with small exercises

Use fake mode. It is fast and costs $0. Run the tests after each change:
`DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib .venv/bin/pytest -q`

### Week 1 — Python and the order flow

| # | Task | Where | How to check |
|---|---|---|---|
| 1 | Run one video order in `/docs`. Write down each status you see. | — | Compare with section 6 |
| 2 | Read `order_flow.py`. Which actions are allowed in `done`? | [order_flow.py](../app/order_flow.py) | `ACTIONS` |
| 3 | Change a fake question text | [fake_ai.py](../app/services/fake_ai.py) | Restart `./dev.sh`, make an order |
| 4 | Add a new category to the hand-made questions | [fallback_questions.py](../app/services/fallback_questions.py) | Add a test like the others |

### Week 2 — FastAPI

| # | Task | Hint |
|---|---|---|
| 5 | Add `GET /api/hello` that returns `{"message": "hi"}` | Copy `get_health` |
| 6 | Add `GET /api/orders/{id}/cost` that returns `real_cost_usd` | Use `load_order` |
| 7 | Make the product name limit 60 letters | `MAX_NAME_LENGTH`; add a test that sends 61 letters and expects 422 |

### Week 3 — Images, video and AI

| # | Task | Hint |
|---|---|---|
| 8 | Make the zoom stronger | `camera_move` in [video_editor.py](../app/services/video_editor.py) |
| 9 | Draw the text in white instead of gold | [text_drawer.py](../app/services/text_drawer.py) |
| 10 | Add a rule: no two options in a question may be the same word in another case ("Roses", "roses") | `clean_options` in [director_shapes.py](../app/services/director_shapes.py) |
| 11 | One real image ad (about $0.01). Read the questions and `real_cost_usd`. | Section 4, "Fake or real" |

### Tips while learning

- **Restart `./dev.sh`** after a Python change. Only the API reloads by itself; the workers do not.
- **Look at the terminal.** Errors show there with the full details and the program's name.
- **Look at `storage/orders/<id>/`.** You can open each photo, preview and result.
- **Use `/docs`** to call one route at a time.

---

## 11. Known limits

These are true today (12 Dec 2026).

| Limit | Why it matters |
|---|---|
| No login and no payments | Credits are counted, but nobody pays yet. Every order is open to anyone with its id. |
| No React app yet | You test with `/docs` or `curl`. |
| Files are kept on this Mac | `storage/` grows; nothing is deleted. A cloud image store comes later. |
| Celery workers do not reload code | Restart `./dev.sh` after a change. |
| Bangla text needs `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` | `dev.sh` sets it. Without it, Bangla text stops with `TextDrawError`. |
| The prices are example numbers | Set after the models are chosen (D73). |
| Pro video needs ComfyUI | Start it by hand. Not tested with the real AI yet. |
| The cheap test models make small mistakes | See section 9.2 and the open points in [task-30](learning/task-30-first-real-run.md). |
| Old folders `storage/uploads/` and `storage/outputs/` | Left over from the old version. Safe to delete. |
| `run.sh` is gone | Use `./dev.sh`. |
