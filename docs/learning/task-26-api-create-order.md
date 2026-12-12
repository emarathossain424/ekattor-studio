# Task 26 — API: create order and upload photos

Card: `kanban-md show 26` · Date: 12 Dec 2026 · Status: done

## In short

- **`POST /api/orders`**: the upload screen. Her photo and her choices go in. The order is saved with its **price** (shown once, D68), the **first credit** is counted (Next, D69), and the director's **questions** start in the background.
- **`POST /api/orders/{id}/photos`**: the **angle photo** the director asked for (D64).
- Every wrong input gets **one simple message**: 400 for a bad photo, 422 for a wrong choice. **Nothing is saved** before all checks pass.
- **Redis down?** The answer is a quick **503** with a simple message, and the order is **not left busy**. This bug was found and fixed in this card.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/routes/orders.py](../../app/routes/orders.py) | changed | `create_order`, `upload_angle_photo` and 8 small helpers. **Read this first.** | 265 |
| [app/worker.py](../../app/worker.py) | changed | `send()` handles "Redis is down": clears busy, saves a message, raises `WorkerNotRunning` | 263 |
| [tests/test_api.py](../../tests/test_api.py) | changed | 15 new tests (26 in total) | 333 |

---

## 2. The flow, step by step

### Rina creates a Reel order

React sends a **form** (like a web form with a file field):

```
POST /api/orders
    photo          = attar.jpg
    tool           = video
    category       = perfume
    place          = reel
    quality        = standard
    length_seconds = 10
    product_name   = Rose Attar          (optional)
    description    = 12 ml, 450 taka      (optional)
```

```
create_order(...)
   │
   │ 1. read_photo(photo)          wrong type? > 15 MB? Pillow cannot open it?  → 400 BAD_PHOTO
   │ 2. check_choices(...)          the first problem in simple words           → 422
   │        (nothing is saved yet: a wrong choice leaves the database empty — a test checks this)
   │
   │ 3. output_type_for("video", "reel")  → "video"      (meta_ad → "video_ad", D12)
   │    Order(...)
   │    total_credits = estimator.order_total([order])   → 18   (1 + 2 + 15)
   │    paid_credits  = PRICE_LIST["director"]            → 1    (Next)
   │    save
   │
   │ 4. save_photo()  → storage/orders/a1b2c3d4/photo_1.png  (always PNG) + a files row
   │
   │ 5. send_job(ask_questions_task)                       (card #24)
   │        Redis down? → worker.send cleared busy, saved the message → 503
   │
   │ 6. read the order again, answer 202 with order_out()
   ▼
202 {"id": "a1b2c3d4", "status": "asking", "busy": true, "total_credits": 18, "paid_credits": 1, ...}
```

React then asks `GET /api/orders/a1b2c3d4` every 2 seconds (card #25) until `status` is `waiting_answers` and the questions are there.

### The director asks for an angle photo

```
POST /api/orders/a1b2c3d4/photos      photo = label.png, question_id = q6
   │ load_order          → 404 if missing
   │ check_step("photos") → 409 if she is not answering questions now (card #5)
   │ read_photo          → 400 if bad
   │ is_photo_question("q6")? no → 422
   │ save_photo → photo_2.png (a files row, note = "q6")
   │ answers["q6"] = "photo_2.png"
   ▼
200 with the order (2 photos now)
```

---

## 3. The main part explained

### The checks, in order (`check_choices`)

| Problem | Message (422) |
|---|---|
| tool is not image or video | Pick "image" or "video". |
| no category | Pick a category. |
| unknown place | "billboard" is not a place we know. |
| Reel/TikTok with Image | A reel is a video. Pick Video. |
| Cover/Google ad with Video | A cover is an image. Pick Image. |
| video without Standard/Pro | Pick Standard or Pro. |
| video length not 5, 8, 10 | Pick 5, 8 or 10 seconds. |
| image with quality or length | Quality and length are only for videos. |
| name > 80 letters | The product name can be at most 80 letters. |
| description > 500 letters | The product description can be at most 500 letters. |

It returns the **first** problem only: one clear message is easier to show than a list.

### Why `tool`, `category` and `place` default to `""`

At first they were "required" (`Form(...)`). Then an **empty** category made FastAPI answer with **its own** technical error list:

```json
{"detail": [{"type": "missing", "loc": ["body", "category"], "msg": "Field required"}]}
```

React would need to handle 2 different error shapes. With `Form("")`, our own check answers instead: `{"detail": "Pick a category."}`. A test checks every wrong choice gives one text message.

### The bug found: "Redis is down" left the order busy forever

`worker.send()` marks the order **busy first** (to stop double clicks, card #24), then puts the job in the line. With Redis down, the second step fails, so the order would stay **busy with no job behind it**. Rina would see a progress bar that never ends.

**Fix:** if sending fails, `send()` clears busy, saves `WORKER_NOT_RUNNING` as the error, and raises `WorkerNotRunning`. The route turns that into **503**. She can press "Try again" later (card #27).

Checked on a real server with Redis really down: **503 in 0.66 seconds**.

---

## 4. Words you need

**Form + file upload (multipart)**
How a browser sends a form with a file. FastAPI reads it with `Form(...)` and `File(...)`:
```python
photo: UploadFile = File(...)       # the file; photo.file.read() gives its bytes
tool: str = Form("")                # a text field; "" if missing
length_seconds: int | None = Form(None)   # turned into a number for us
```

**`UploadFile.content_type`**
What the browser **says** the file is (`image/png`). It can lie, so we also open it with Pillow.

**`status_code=202`**
"Accepted": the order is saved, the slow work continues in the background.

**400 / 422 / 503**

| Code | Meaning here |
|---|---|
| 400 | the photo itself is bad |
| 422 | the photo is fine, a choice is wrong |
| 503 | our worker line is not running; try again soon |

---

## 5. Try it yourself

```bash
# Start the API, then in another terminal:
.venv/bin/uvicorn app.main:app --reload --port 8000

curl -F photo=@static/sample-attar.png -F tool=image -F category=perfume -F place=reel \
     http://127.0.0.1:8000/api/orders
# {"detail":"A reel is a video. Pick Video."}

curl -F photo=@static/sample-attar.png -F tool=video -F category=perfume -F place=reel \
     -F quality=standard -F length_seconds=10 http://127.0.0.1:8000/api/orders
# today: 503 (Redis is not running). After card #28 starts Redis: 202 and the order.

# Or use http://127.0.0.1:8000/docs → POST /api/orders → "Try it out" (it has a file button)

.venv/bin/pytest tests/test_api.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_api.py -q` | 12 failed (expected) |
| First run | `pytest -q` | 1 failed: an empty category gave FastAPI's own error list (section 3) |
| Redis down, by hand | a job sent with no Redis | error after 0.7 s → found the "stuck busy" bug |
| After the fixes | `pytest -q` | `256 passed` |
| **Real server** | `curl` with the sample photo | 503 (Redis down) in 0.66 s; 422 for Reel + Image; 400 for a text file |

---

## 7. Different from the plan

1. **`WorkerNotRunning` and 503** (section 3): not in the plan, found while checking.
2. **tool, category, place default to `""`**, so every problem gets one simple message.
3. **Her photo is always saved as PNG** (`photo_1.png`), whatever she uploads.
4. **The angle photo** saves its question id in the file's `note`, and her answer to that question is the photo's name.
5. **`campaign` is refused for now** ("Pick image or video"). Campaign is card #33.

---

## 8. What you learned

1. **Check everything first, then save.** A wrong input must leave nothing behind.
2. **Never trust what a file says it is.** Open it.
3. When step 2 of a 2-step action fails, **undo step 1** (busy), or the app gets stuck.

## Next card

**#27 — API: answers, preview, edits, retry.** The routes that move an order on: send answers, approve or change the preview, ask for an edit, and "Try again".
