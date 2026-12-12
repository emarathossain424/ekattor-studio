# Generation API Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the FastAPI backend for the director flow: photo + words in → questions → (check image) → plan → final image or video → edits.

**Architecture:** FastAPI answers at once and saves orders in SQLite. Celery workers (waiting lines in Redis) do all slow work: OpenRouter calls for the director and images, FFmpeg for Standard video, ComfyUI for Pro video. React polls `GET /api/orders/{id}`.

**Tech Stack:** Python 3.12, FastAPI, SQLModel (SQLite), Celery + Redis, httpx, Pillow, FFmpeg, ComfyUI, pytest.

**Spec:** [docs/superpowers/specs/2026-12-09-generation-api-design.md](../specs/2026-12-09-generation-api-design.md) — read it first. Section numbers below (like "spec 7.3") point into it.

> **Update 2026-12-09:** the old template code (`app/`, `templates/`, `static/guide.html`, `run.sh`) was **deleted before the build started**, so the owner can watch the new code grow. Every "Modify" or "Rewrite" below means "create a new file". Where a task reuses old code (fonts in Task 1, `text_image` in Task 6, `DemoEngine`, `join`, `add_music` in Task 8), read it with `git show 9ae1f56:<path>`. Task 12's delete step is already done.

## Global Constraints

- The owner is learning Python through this code. Short functions, one job per file, plain names, a docstring at the top of every file saying what it does in simple English. No clever tricks (no metaclasses, no decorators you write yourself, no deep inheritance).
- All routes start with `/api`. Slow work answers `202 Accepted`. A route that does not match the order status answers `409`.
- Output types: `image`, `image_ad`, `video`, `video_ad`. Quality: `standard`, `pro` (videos only; empty for images).
- Description must be 30–40 words.
- Director asks 5–8 questions. Question types: `choice`, `text`, `photo`.
- Text on images/videos is drawn by our code (Pillow), never by the AI.
- Default video: 9:16 tall. Standard = 3 scene pictures, about 10 seconds. Pro = 2 shots of 4 seconds.
- Credit formula: `ceil(cost_usd * CREDIT_MARGIN / CREDIT_VALUE_USD)`. Defaults: `CREDIT_VALUE_USD=0.008`, `CREDIT_MARGIN=3`, `LOCAL_VIDEO_COST_PER_SECOND=0.01`, `DIRECTOR_CALLS=4`, `DIRECTOR_AVG_TOKENS=3000`.
- Celery: queue `ai` (concurrency 4), queue `video` (concurrency 1, Pro results only).
- Fake mode (`DIRECTOR_ENGINE=fake`, `IMAGE_ENGINE=fake`, `VIDEO_ENGINE=demo`) must run the whole flow for $0. All automated tests use fake mode. No test may call OpenRouter or ComfyUI for real.
- `OPENROUTER_API_KEY` lives only in `.env`. `.env` is never committed.
- This folder is not a git repository yet. Commit steps apply only if the owner runs `git init` first; otherwise skip them.

## Review Focus

1. **Wrong upload** (a PDF, a 40 MB photo, an empty file) → `400` with a simple message, nothing saved. Test in Task 11.
2. **Double click** (the same POST sent twice while `busy` is true) → second call answers `409`, only one Celery task runs. Test in Task 11.
3. **Missing answers** (a question has no answer, or a `photo` question has no uploaded photo) → `422` that names the missing question ids. Test in Task 11.
4. **Bangla text** (`৳1200`, "ঈদ অফার") is drawn with the Bangla font and does not crash. Test in Task 6.
5. **Worker crash** (any exception in a task) never leaves `busy = true`; `error` gets a simple message. Test in Task 10.

---

## File map

| File | New / change | Job |
|---|---|---|
| `requirements.txt` | change | add new libraries |
| `.env.example` | new | all settings with example values |
| `app/config.py` | rewrite | settings from `.env` (pydantic-settings) |
| `app/db.py` | new | SQLite engine and session |
| `app/models.py` | new | `Order`, `File`, `VersionFile` tables |
| `app/order_flow.py` | new | the state machine |
| `app/services/openrouter.py` | new | the only file that calls OpenRouter |
| `app/services/director.py` | new | director jobs + plan shapes |
| `app/services/fake_ai.py` | new | fake director and fake image maker |
| `prompts/*.txt` | new | director instructions |
| `app/services/image_maker.py` | new | make images (OpenRouter or fake) |
| `app/services/text_drawer.py` | new | draw text on images |
| `app/services/files.py` | new | save files, fingerprints, reuse |
| `app/services/video_engines/` | new | `base.py`, `demo.py`, `comfyui.py` |
| `app/services/standard_video.py` | new | FFmpeg effects on scene pictures |
| `app/services/video_editor.py` | change | text drawing moves out; join + music stay |
| `app/services/estimator.py` | new | credit estimates |
| `app/services/result_maker.py` | new | check image + final results, reuses unchanged parts |
| `app/worker.py` | new | Celery app + tasks |
| `app/schemas.py` | rewrite | API request/answer shapes |
| `app/routes/orders.py` | new | the routes |
| `app/main.py` | rewrite | app, CORS, routes, `/files` |
| `workflows/ltx_image_to_video.json` | new (manual) | ComfyUI workflow with placeholders |
| `dev.sh` | new | start everything |
| `tests/` | new | pytest tests |

Old files removed in Task 12: `app/jobs.py`, `app/services/template_store.py`, `app/services/prompt_builder.py`, `app/services/reel_maker.py`, `templates/`, `static/guide.html`.

---

### Task 1: Setup and settings

**Files:**
- Modify: `requirements.txt`
- Create: `.env.example`, `.gitignore`, `tests/__init__.py`, `tests/conftest.py`, `tests/test_config.py`
- Rewrite: `app/config.py`

**Interfaces:**
- Produces: `from app.config import settings` — a `Settings` object (pydantic-settings `BaseSettings`, reads `.env`). Fields and defaults:
  - `OPENROUTER_API_KEY: str = ""`, `DIRECTOR_MODEL: str = ""`, `IMAGE_MODEL: str = ""`
  - `DIRECTOR_ENGINE: str = "fake"`, `IMAGE_ENGINE: str = "fake"`, `VIDEO_ENGINE: str = "demo"`
  - `COMFYUI_URL: str = "http://127.0.0.1:8188"`, `REDIS_URL: str = "redis://localhost:6379/0"`
  - `DATABASE_URL: str = "sqlite:///storage/studio.db"`, `STORAGE_DIR: Path = PROJECT_DIR / "storage"`
  - `FRONTEND_ORIGINS: list[str] = ["http://localhost:5173"]`
  - `CREDIT_VALUE_USD: float = 0.008`, `CREDIT_MARGIN: float = 3`, `LOCAL_VIDEO_COST_PER_SECOND: float = 0.01`, `DIRECTOR_CALLS: int = 4`, `DIRECTOR_AVG_TOKENS: int = 3000`
  - `VIDEO_WIDTH: int = 448`, `VIDEO_HEIGHT: int = 768` (9:16, multiples of 32 for LTX), `FPS: int = 24`
  - `FONT_ENGLISH`, `FONT_BANGLA`: same paths as today's `config.py`
  - `PROJECT_DIR`, `PROMPTS_DIR`, `WORKFLOWS_DIR` as module constants
- Produces: `tests/conftest.py` fixture `test_settings` (autouse): points `DATABASE_URL` to a temp SQLite file and `STORAGE_DIR` to `tmp_path`, forces fake engines.

- [ ] **Step 1:** Add to `requirements.txt`: `sqlmodel`, `pydantic-settings`, `celery[redis]`, `httpx`, `pytest`. Run `uv pip install -r requirements.txt --python .venv/bin/python` (this `.venv` was made with uv and has no pip). Expected: installs with no error.
- [ ] **Step 2:** Run `brew install redis`. Expected: `redis-server --version` prints a version.
- [ ] **Step 3: Write the failing test** `tests/test_config.py::test_defaults_are_fake_and_free`: assert `settings.DIRECTOR_ENGINE == "fake"`, `settings.IMAGE_ENGINE == "fake"`, `settings.VIDEO_ENGINE == "demo"`, `settings.CREDIT_VALUE_USD == 0.008`, `settings.VIDEO_WIDTH % 32 == 0 and settings.VIDEO_HEIGHT % 32 == 0`.
- [ ] **Step 4:** Run `.venv/bin/pytest tests/test_config.py -v`. Expected: FAIL (no `settings`).
- [ ] **Step 5:** Rewrite `app/config.py` as above. Write `.env.example` with every field and a comment line each. `.gitignore`: `.env`, `.venv/`, `storage/`, `__pycache__/`.
- [ ] **Step 6:** Run the test. Expected: PASS.
- [ ] **Step 7:** Commit: `feat: settings from .env`.

Note: the old code still imports `config.VIDEO_ENGINE` etc. Keep those old names working as plain module-level aliases until Task 12 removes the old code.

---

### Task 2: Database tables

**Files:**
- Create: `app/db.py`, `app/models.py`, `tests/test_models.py`

**Interfaces:**
- Produces: `app.db.engine`, `app.db.create_tables() -> None`, `app.db.get_session()` (FastAPI dependency, yields `Session`), `app.db.new_session() -> Session` (for workers). SQLite with `check_same_thread=False` and `PRAGMA journal_mode=WAL` (two programs write at once).
- Produces in `app/models.py` (SQLModel, `table=True`), fields exactly as spec 7.1 and 7.2:
  - `Order`: `id: str` (primary key, default `uuid4().hex[:8]`), `owner_id: str | None`, `output_type: str`, `quality: str | None`, `description: str`, `status: str = "asking"`, `busy: bool = False`, `step_text: str = ""`, `progress: int = 0`, `error: str | None`, `questions: list = []` (JSON column), `answers: dict = {}` (JSON), `plan: dict | None` (JSON), `current_version: int = 0`, `estimated_credits: int = 0`, `real_cost_usd: float = 0`, `created_at`, `updated_at: datetime`
  - `File`: `id: int` (auto), `order_id: str` (foreign key), `kind: str`, `path: str`, `approved: bool = False`, `note: str | None`, `fingerprint: str | None` (index), `cost_usd: float = 0`
  - `VersionFile`: `order_id: str`, `version: int`, `file_id: int` (composite primary key)
  - `Order.set_progress(step_text: str, progress: int) -> None` helper.

- [ ] **Step 1: Write failing tests:** `test_order_saves_and_loads_json_fields` (save an order with `questions=[{"id":"q1"}]`, `answers={"q1":"x"}`, load in a new session, assert equal); `test_order_id_is_8_chars`.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_models.py -v`. Expected: FAIL (import error).
- [ ] **Step 3:** Implement `app/db.py` and `app/models.py`. Use `sa_column=Column(JSON)` for JSON fields.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: order and file tables`.

---

### Task 3: The state machine

**Files:**
- Create: `app/order_flow.py`, `tests/test_order_flow.py`

**Interfaces:**
- Produces:
  - Status constants: `ASKING, WAITING_ANSWERS, MAKING_CHECK_IMAGE, WAITING_IMAGE_OK, WRITING_PLAN, WAITING_PLAN_OK, MAKING_RESULT, DONE` (strings equal to the names in spec 7.3, lower case).
  - `is_video(order) -> bool` (`output_type` in `video`, `video_ad`)
  - `ACTIONS`: the customer actions `"answers"`, `"check_image"`, `"plan"`, `"edits"`.
  - `allowed(order, action: str) -> bool` — False if `order.busy`; otherwise true only for: `answers`→`waiting_answers`; `check_image`→`waiting_image_ok` and video; `plan`→`waiting_plan_ok`; `edits`→`done`.
  - `after_answers(order) -> str` → `making_check_image` for video, `writing_plan` for image.
  - `FlowError(Exception)` with a simple message, raised by `require(order, action)`.

- [ ] **Step 1: Write failing tests:**
  - `test_image_answers_go_to_plan`: image order → `after_answers` == `"writing_plan"`.
  - `test_video_answers_go_to_check_image`.
  - `test_check_image_not_allowed_for_image_orders`: image order in `waiting_image_ok` → `allowed(..., "check_image")` is False.
  - `test_nothing_allowed_while_busy`: busy order in `waiting_answers` → `allowed(..., "answers")` is False.
  - `test_edits_only_when_done`.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_order_flow.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `app/order_flow.py` with a plain dict `{action: required_status}`.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: order state machine`.

---

### Task 4: OpenRouter client

**Files:**
- Create: `app/services/openrouter.py`, `tests/test_openrouter.py`

**Interfaces:**
- Produces:
  - `class OpenRouterError(Exception)` — simple message, for example "The AI service did not answer".
  - `chat_json(model: str, system: str, text: str, images: list[Path], schema: dict, client: httpx.Client | None = None) -> tuple[dict, float]` — POST `/chat/completions` with images as base64 data URLs, `response_format={"type": "json_schema", "json_schema": {"name": "answer", "schema": schema, "strict": True}}`, `usage={"include": True}`. Returns (parsed JSON, `usage.cost` or 0).
  - `make_image(model: str, prompt: str, references: list[Path], out_path: Path, client=None) -> float` — POST `/chat/completions` with `modalities=["image","text"]`, saves the first returned image to `out_path`, returns cost. Copy the request/answer handling from `~/Documents/ai-studio/model-lab/lab.py` (around line 234).
  - `get_prices(client=None) -> dict[str, dict]` — model id → `{"prompt": float, "completion": float, "image": float}` from `GET /models` and `GET /models?output_modalities=image`; cached in `STORAGE_DIR/prices.json`, downloaded again only if the file is older than 24 hours.
  - The `client` parameter exists so tests can pass `httpx.Client(transport=httpx.MockTransport(handler))`.

- [ ] **Step 1: Write failing tests** (all with `MockTransport`, no network):
  - `test_chat_json_returns_parsed_answer_and_cost`: handler returns `{"choices":[{"message":{"content":"{\"a\":1}"}}],"usage":{"cost":0.002}}` → `({"a": 1}, 0.002)`; also assert the request had header `Authorization: Bearer <key>`.
  - `test_chat_json_raises_simple_error_on_500`: handler returns 500 → `OpenRouterError`.
  - `test_make_image_saves_png`: handler returns one base64 PNG → file exists, cost returned.
  - `test_prices_are_cached_for_a_day`: two calls, handler called once.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_openrouter.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. Timeout 120 s for chat, 300 s for images.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: OpenRouter client`.

---

### Task 5: The director (and the fake director)

**Files:**
- Create: `app/services/director.py`, `app/services/fake_ai.py`, `prompts/ask_questions.txt`, `prompts/image_prompt.txt`, `prompts/write_plan.txt`, `prompts/apply_changes.txt`, `tests/test_director.py`

**Interfaces:**
- Produces (Pydantic models in `director.py`):
  - `Question(id: str, text: str, type: Literal["choice","text","photo"], options: list[str] = [])`
  - `TextItem(text: str, place: Literal["top","center","bottom"], size: int)`
  - `Picture(id: str, prompt: str, seconds: float = 0, effect: str = "")` — scene picture (Standard), start picture (Pro), or the final image
  - `Shot(id: str, picture_id: str, video_prompt: str, seconds: float)` — Pro only
  - `Plan(plan_text: str, pictures: list[Picture], shots: list[Shot] = [], texts: list[TextItem] = [], music: bool)`
- Produces functions (each returns `(result, cost_usd)`):
  - `ask_questions(order, photos: list[Path]) -> tuple[list[Question], float]` — must return 5–8 questions
  - `write_image_prompt(order, photos: list[Path], changes: str | None) -> tuple[str, float]`
  - `write_plan(order, photos: list[Path]) -> tuple[Plan, float]`
  - `apply_changes(order, plan: Plan, changes: str, photos: list[Path]) -> tuple[Plan, float]`
- Rules: if `settings.DIRECTOR_ENGINE == "fake"`, call the same-named function in `fake_ai.py`. If the JSON shape is wrong (Pydantic `ValidationError`) or there are not 5–8 questions, ask OpenRouter once more; then raise `DirectorError("The director could not plan this. Please try again.")`.
- `prompts/*.txt`: plain text with `{description}`, `{output_type}`, `{quality}`, `{answers}`, `{changes}` slots. They must tell the model: never invent name, price or offer (ask instead); never put text inside AI images; keep the product exactly the same; image vs ad meaning from spec 2.5; Standard = 3 pictures ~10 s, Pro = 2 shots × 4 s.
- `fake_ai.py`: fixed 6 questions (one of each type, including a `photo` question only for videos); fixed plans with the right number of pictures/shots for each option; `apply_changes` returns the same plan with `changes` appended to `plan_text` and, if the change text contains "price", only `texts` changed.

- [ ] **Step 1: Write failing tests:**
  - `test_fake_questions_are_5_to_8_and_valid`
  - `test_fake_plan_shapes`: image → 1 picture, no shots; video standard → 3 pictures; video pro → 2 pictures + 2 shots of 4 seconds; `video` and `image` have no `texts`, `*_ad` have texts.
  - `test_bad_json_is_asked_again_then_fails`: monkeypatch `openrouter.chat_json` to return `{"wrong": 1}` twice → `DirectorError`, called exactly 2 times.
  - `test_good_json_on_second_try_works`.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_director.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. Build the JSON schema with `Model.model_json_schema()`.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: AI director`.

---

### Task 6: Images, text drawing and file reuse

**Files:**
- Create: `app/services/image_maker.py`, `app/services/text_drawer.py`, `app/services/files.py`, `tests/test_images.py`, `tests/test_files.py`
- Modify: `app/services/video_editor.py` (remove `text_image`, import from `text_drawer`)

**Interfaces:**
- Produces `image_maker.make_image(prompt: str, references: list[Path], out_path: Path) -> float` — OpenRouter (`settings.IMAGE_MODEL`) or, in fake mode, copies the first reference resized to `VIDEO_WIDTH × VIDEO_HEIGHT` and returns 0.
- Produces `text_drawer.text_layer(text: str, place: str, size: int, width: int, height: int) -> Image` (moved from today's `VideoEditor.text_image`, same look) and `text_drawer.draw_texts(image_path: Path, texts: list[TextItem], out_path: Path) -> Path`.
- Produces in `files.py`:
  - `order_dir(order_id: str) -> Path` (`STORAGE_DIR/orders/<id>/`, created)
  - `fingerprint(*parts) -> str` — first 16 hex chars of SHA-256 of the parts joined with `"|"`; Path parts use the file's content hash, not its name.
  - `find_reusable(session, order_id: str, fingerprint: str) -> File | None`
  - `add_file(session, order_id, kind, path, fingerprint=None, cost_usd=0, note=None) -> File`
  - `photos_for(session, order_id) -> list[Path]` (customer photos, first one first)
  - `reference_images(session, order) -> list[Path]` — approved check image first (if any), then customer photos (spec 9.2).
  - `public_url(path: Path) -> str` → `/files/orders/<id>/<name>`

- [ ] **Step 1: Write failing tests:**
  - `test_fake_image_has_video_size`
  - `test_draw_bangla_text` (texts `"৳1200"` and `"ঈদ অফার"`; output exists, no exception) — Review Focus 4
  - `test_fingerprint_same_parts_same_code` and `test_fingerprint_changes_when_image_content_changes`
  - `test_reference_images_put_approved_check_image_first`
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_images.py tests/test_files.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: image maker, text drawer, file reuse`.

---

### Task 7: Credit estimates

**Files:**
- Create: `app/services/estimator.py`, `tests/test_estimator.py`

**Interfaces:**
- Produces:
  - `OPTIONS`: list of 6 `(output_type, quality)` pairs: `("image", None)`, `("image_ad", None)`, `("video","standard")`, `("video","pro")`, `("video_ad","standard")`, `("video_ad","pro")`.
  - `estimate_cost(output_type: str, quality: str | None, prices: dict) -> float` — counts from spec 10.2: director = `DIRECTOR_CALLS × DIRECTOR_AVG_TOKENS × (prompt + completion price) / 2`; image = 1 final image; video = 1 check image + 3 scene pictures (standard) or + 2 start pictures + 8 s × `LOCAL_VIDEO_COST_PER_SECOND` (pro).
  - `to_credits(cost_usd: float) -> int` = `ceil(cost_usd * CREDIT_MARGIN / CREDIT_VALUE_USD)`.
  - `all_estimates(prices: dict) -> list[dict]` → `[{"output_type", "quality", "credits"}]`.

- [ ] **Step 1: Write failing tests:**
  - `test_spec_example_is_60_credits`: `to_credits(0.16) == 60`.
  - `test_pro_costs_more_than_standard` and `test_image_ad_same_as_image`.
  - `test_six_options`.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_estimator.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: credit estimates`.

---

### Task 8: Video engines and Standard video

**Files:**
- Create: `app/services/video_engines/__init__.py`, `base.py`, `demo.py`, `comfyui.py`, `app/services/standard_video.py`, `workflows/ltx_image_to_video.json`, `tests/test_video.py`
- Modify: `app/services/video_engine.py` (keep only `LocalLTXEngine`, add a top note: "learning example, not used by the new flow")

**Interfaces:**
- Produces `base.VideoEngine` (a `typing.Protocol`) with `make_shot(start_image: Path, prompt: str, seconds: float, seed: int, out_path: Path, report: Callable[[str, int], None]) -> float` (returns cost).
- Produces `video_engines.get_engine(name: str) -> VideoEngine` for `"demo"`, `"comfyui"`; any other name raises `ValueError`.
- `demo.DemoEngine`: today's FFmpeg zoom, cost 0.
- `comfyui.ComfyUIEngine(client: httpx.Client | None = None)`:
  1. `GET /system_stats` — if it fails, raise `VideoError("Video maker is not running")`.
  2. `POST /upload/image` with the start image.
  3. Load `workflows/ltx_image_to_video.json` as text, replace `"{{PROMPT}}"`, `"{{IMAGE}}"`, `{{SEED}}`, `{{FRAMES}}`, `{{WIDTH}}`, `{{HEIGHT}}`, then `json.loads`. Frames = `round(seconds * FPS / 8) * 8 + 1`.
  4. `POST /prompt` → `prompt_id`. 5. Every 3 s `GET /history/{prompt_id}` until done; fail after 15 minutes. 6. Download the video with `GET /view?filename=...`. Cost = `seconds × LOCAL_VIDEO_COST_PER_SECOND`.
- `standard_video.animate(pictures: list[Path], seconds: list[float], effects: list[str], out_path: Path) -> float` — one FFmpeg clip per picture using effect `"zoom_in"`, `"zoom_out"`, `"pan_left"`, `"pan_right"` (unknown → `"zoom_in"`), then `VideoEditor.join`. Returns total seconds.
- **Manual step for the owner** (the workflow file): install ComfyUI, build an LTX image-to-video graph in its editor, use "Export (API)", and put the placeholders above into the prompt, image, seed, length, width and height fields. Until then, commit a placeholder file and keep `VIDEO_ENGINE=demo`.

- [ ] **Step 1: Write failing tests:**
  - `test_demo_engine_makes_mp4` (real FFmpeg, 1-second shot, small image)
  - `test_standard_video_three_pictures` (3 small images, 1 s each, output exists)
  - `test_comfyui_not_running_gives_simple_error` (MockTransport: connection error → `VideoError`, message "Video maker is not running")
  - `test_comfyui_fills_placeholders` (MockTransport records the `/prompt` body; assert the prompt text and seed are inside, frames = 97 for 4 s)
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_video.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: video engines and standard video`.

---

### Task 9: Result makers

**Files:**
- Create: `app/services/result_maker.py`, `tests/test_result_maker.py`

**Interfaces:**
- Consumes: `Plan` (Task 5), `image_maker`, `text_drawer`, `files` (Task 6), `video_engines`, `standard_video`, `VideoEditor` (Task 8).
- Produces `make_result(session, order) -> int` — makes the next version from `order.plan`, returns the new version number. For every picture and shot: make its fingerprint from (prompt, seconds, seed, reference images, effect); reuse the old file if `find_reusable` finds it; otherwise make it and add its cost to `order.real_cost_usd`. Then:
  - `image`: final picture → result.
  - `image_ad`: final picture → `draw_texts` → result.
  - `video` standard: `standard_video.animate` → music → result. Pro: `get_engine(VIDEO_ENGINE).make_shot` per shot → `VideoEditor.join` → music → result.
  - `video_ad`: same as video, with texts.
  - Link every used file to the version in `VersionFile`. Update `order.set_progress(...)` between parts.
- Produces `make_check_image(session, order, changes: str | None) -> File` — director image prompt + `make_image` with the customer photos; saved as kind `check_image`.
- Seed: `int(order.id, 16) % 1_000_000` (same order = same seed, so fingerprints are stable).
- Because finished parts are reused by fingerprint, "Try again" after a failure continues from the part that failed (spec 7.3). No extra code is needed for this.

- [ ] **Step 1: Write failing tests** (fake mode, demo engine):
  - `test_image_ad_result_is_png_version_1`
  - `test_video_standard_result_is_mp4`
  - `test_price_edit_reuses_pictures`: make version 1 of a `video_ad`; change only `plan.texts`; make version 2; assert `image_maker.make_image` was not called again (monkeypatch a counter) and both versions point to the same picture files.
  - `test_retry_after_failure_reuses_finished_parts`: Pro, make the engine fail on shot 2 once; call again; shot 1 is not made again.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_result_maker.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: result maker with reuse`.

---

### Task 10: Celery worker

**Files:**
- Create: `app/worker.py`, `tests/test_worker.py`

**Interfaces:**
- Produces `celery_app = Celery("studio", broker=settings.REDIS_URL)`, `task_default_queue="ai"`, `task_acks_late=True`, `worker_prefetch_multiplier=1`.
- Produces tasks (each takes `order_id: str`, opens `new_session()`, calls one service, sets the next status):

  | Task | Does | Next status |
  |---|---|---|
  | `ask_questions_task(order_id)` | `director.ask_questions` | `waiting_answers` |
  | `check_image_task(order_id, changes=None)` | `result_maker.make_check_image` | `waiting_image_ok` |
  | `write_plan_task(order_id, changes=None)` | `director.write_plan`, or `apply_changes` when `changes` is set | `waiting_plan_ok` |
  | `make_result_task(order_id, changes=None)` | if `changes`: `apply_changes` first; then `result_maker.make_result` | `done` |

- Produces `run_step(order_id, work: Callable[[Session, Order], str], step_text: str) -> None` — the one shared wrapper: sets `busy=True`, `error=None`, `step_text`; calls `work`; sets the returned status; on **any** exception sets `error` to a simple message (the exception's own message for `OpenRouterError`, `DirectorError`, `VideoError`; "Something went wrong. Please try again." for anything else), logs the full traceback; **always** sets `busy=False` (`finally`). Review Focus 5.
- `OpenRouterError` is retried 2 times by Celery (`autoretry_for=(OpenRouterError,)`, `retry_backoff=True`, `max_retries=2`).
- Produces `send(task, order) -> None` — `make_result_task` goes to queue `"video"` when `order.quality == "pro"`, everything else to `"ai"`. Sets `busy=True` before sending.
- Produces `retry(order) -> None` — picks the task from `order.status` (`asking`→ask, `making_check_image`→check, `writing_plan`→plan, `making_result`→result) and sends it.

- [ ] **Step 1: Write failing tests** (set `celery_app.conf.task_always_eager = True` in the test):
  - `test_ask_questions_task_moves_to_waiting_answers`
  - `test_crash_clears_busy_and_sets_simple_error`: monkeypatch the director to raise `KeyError` → `busy is False`, `error == "Something went wrong. Please try again."`, status unchanged.
  - `test_pro_result_goes_to_video_queue` (patch `apply_async`, assert `queue="video"`).
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_worker.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run tests. Expected: PASS.
- [ ] **Step 5:** Commit: `feat: celery worker tasks`.

---

### Task 11: API routes

**Files:**
- Rewrite: `app/schemas.py`, `app/main.py`
- Create: `app/routes/__init__.py`, `app/routes/orders.py`, `tests/test_api.py`

**Interfaces:**
- Produces in `schemas.py`: `OrderOut` (exact fields of the spec 8.1 example: `id, output_type, quality, status, busy, step_text, progress, error, estimated_credits, questions, answers, check_image_url, plan_text, results: list[ResultOut]`), `ResultOut(version, url, changes)`, `AnswersIn(answers: dict[str, str])`, `DecisionIn(ok: bool, changes: str | None)` (when `ok` is False, `changes` must be non-empty), `EditIn(changes: str)`, `EstimateOut(output_type, quality, credits)`.
- Produces `order_out(session, order) -> OrderOut`.
- Routes exactly as spec section 8 (10 routes + `/files` static mount on `STORAGE_DIR`). Each route body: load order (404 "Order not found") → `order_flow.require` (409 with its message) → save input → `worker.send(...)` → `202` with `order_out`.
- Upload rules (routes 2 and 4): allowed types `image/png`, `image/jpeg`, `image/webp`; max 15 MB; Pillow must open it; else `400` "Please upload a photo (PNG, JPG or WEBP, up to 15 MB)". Review Focus 1.
- `POST /api/orders` also checks: description 30–40 words (`422` "Please write 30 to 40 words about your product"), valid `output_type`, `quality` required for videos and empty for images. Saves `estimated_credits` from `estimator`.
- `POST /answers`: every question id must have an answer, and every `photo` question must have an uploaded photo; else `422` listing the missing ids. Review Focus 3.
- `main.py`: `FastAPI(title="Ekattor Studio API")`, `CORSMiddleware` with `settings.FRONTEND_ORIGINS`, `create_tables()` at startup, include router, mount `/files`.
- `/api/health`: `{"redis": bool, "comfyui": bool, "openrouter_key": bool}`, each check with a 2-second timeout.

- [ ] **Step 1: Write failing tests** (FastAPI `TestClient`, eager Celery, fake mode):
  - `test_full_image_ad_flow`: create → questions ready → answers → plan ready → confirm → `done`, one PNG result; `GET /files/...` of it returns 200.
  - `test_full_video_standard_flow`: create → upload photo for the photo question → answers → check image → `{"ok": true}` → plan → confirm → `done`, MP4 result.
  - `test_check_image_change_makes_new_check_image`: `{"ok": false, "changes": "gold cap"}` → still `waiting_image_ok`, new `check_image_url`.
  - `test_edit_makes_version_2`.
  - `test_wrong_upload_is_400` (a text file, and a 16 MB file).
  - `test_double_click_is_409`: set `busy=True` in the DB, POST answers → 409.
  - `test_missing_answer_is_422_and_names_ids`.
  - `test_check_image_route_409_for_image_orders`.
  - `test_description_word_count`: 10 words → 422.
  - `test_estimates_returns_6_options`.
- [ ] **Step 2:** Run `.venv/bin/pytest tests/test_api.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `.venv/bin/pytest -v` (all tests). Expected: all PASS.
- [ ] **Step 5:** Commit: `feat: generation API routes`.

---

### Task 12: Clean up, start script, docs, real run

**Files:**
- Delete: `app/jobs.py`, `app/services/template_store.py`, `app/services/prompt_builder.py`, `app/services/reel_maker.py`, `templates/`, `static/guide.html`
- Create: `dev.sh`
- Modify: `README.md`, `run.sh`, `docs/LEARNING_GUIDE.md` (sections 3–8: new files and flow), `app/config.py` (remove the old aliases from Task 1)

- [ ] **Step 1:** Delete the old files. Run `grep -rn "jobs\|template_store\|prompt_builder\|reel_maker" app tests`. Expected: no matches.
- [ ] **Step 2:** Run `.venv/bin/pytest -v`. Expected: all PASS.
- [ ] **Step 3:** Write `dev.sh`: starts `redis-server`, the two Celery workers (`-Q ai --concurrency 4`, `-Q video --concurrency 1`) and uvicorn with `--reload`; stops all of them on Ctrl+C (`trap 'kill 0' EXIT`). ComfyUI is started by hand (only needed for Pro).
- [ ] **Step 4: Fake run by hand.** `./dev.sh`, open `http://127.0.0.1:8000/docs`, run the full `video_ad` Standard flow with `static/sample-attar.png`. Expected: status reaches `done`, the video plays.
- [ ] **Step 5: Real run by hand (costs a few cents).** Put the real key and models in `.env`, set `DIRECTOR_ENGINE=openrouter`, `IMAGE_ENGINE=openrouter`, run one `image_ad` order. Expected: 5–8 sensible questions; plan text in plain words; final image keeps the real bottle; `real_cost_usd` > 0 and close to the estimate.
- [ ] **Step 6:** Update `README.md` (how to start, the 5 programs) and `docs/LEARNING_GUIDE.md`.
- [ ] **Step 7:** Commit: `chore: remove template flow, add dev script and docs`.
