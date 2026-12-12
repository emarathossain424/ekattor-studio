# Task 25 — API: app setup, order view, prices, health

Card: `kanban-md show 25` · Date: 12 Dec 2026 · Status: done

## In short

- **The first API you can open in a browser.** Start it, then open `http://127.0.0.1:8000/docs`.
- 3 routes: **one order** (`GET /api/orders/{id}`), **the price list** (`GET /api/prices`), **health** (`GET /api/health`).
- Photos, previews and results are served at `/files/...`.
- **CORS** lets the React app (another address) call this API.
- Checked with a **real** server, not only tests.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/main.py](../../app/main.py) | new | `create_app()`: routes, `/files`, CORS, tables at start. **Read this first.** | 57 |
| [app/routes/orders.py](../../app/routes/orders.py) | new | the 3 routes and 2 health checks | 73 |
| [app/schemas.py](../../app/schemas.py) | new | `OrderOut`, `PhotoOut`, `ResultOut`, `order_out()` | 125 |
| [app/routes/\_\_init\_\_.py](../../app/routes/__init__.py) | new, empty | makes `routes` a package | 0 |
| [tests/test_api.py](../../tests/test_api.py) | new | 11 tests with a fake browser | 153 |

---

## 2. The flow, step by step

### React asks "how is order a1b2c3d4?" (every 2 seconds)

```
React ──GET /api/orders/a1b2c3d4──▶ uvicorn (the web server)
                                       │
                                       ▼
                              FastAPI finds the route   @router.get("/orders/{order_id}")
                                       │   order_id = "a1b2c3d4"  (from the address)
                                       │   session  = get_session()   ← Depends: FastAPI gives a session,
                                       │                                and closes it after
                                       ▼
                              get_order(order_id, session)
                                       │   order = session.get(Order, "a1b2c3d4")
                                       │   none? → HTTPException 404 "Order not found"
                                       ▼
                              order_out(session, order)      (schemas.py)
                                       │   photos_out()           her photos + upgraded copies
                                       │   newest_preview_url()   the newest preview
                                       │   results_out()          version 1, 2... with their address
                                       ▼
                              OrderOut → JSON → React draws the screen
```

**The answer, for Rina's Reel on the preview screen:**

```json
{
  "id": "a1b2c3d4", "output_type": "video", "place": "reel",
  "status": "waiting_preview_ok", "busy": false,
  "step_text": "Your preview is ready", "progress": 100, "error": null,
  "total_credits": 18, "paid_credits": 3,
  "plan_text": "A 10-second tall video with 3 scenes and music.",
  "photos": [{"id": 1, "url": "/files/orders/a1b2c3d4/photo_1.png",
              "upgraded_url": "/files/orders/a1b2c3d4/upgraded_1.png", "use_original": false}],
  "preview_image_url": "/files/orders/a1b2c3d4/preview_1.png",
  "results": []
}
```

| React sees | React shows |
|---|---|
| `busy: true` | the progress bar with `step_text` and `progress`; buttons disabled |
| `error` is not null | the message, and a "Try again" button (card #27) |
| `status: "waiting_preview_ok"` | the preview screen: photos before/after, `plan_text`, the preview |
| `results` | the finished versions to download |

---

## 3. The main part explained

### `create_app()` — why a function

```python
def create_app():
    app = FastAPI(...)
    ...add CORS, routes, /files...
    return app

app = create_app()          # what uvicorn runs
```

`/files` must point at the storage folder. Tests move storage into a **temp folder** (conftest.py) before they run. A function lets each test build a fresh app **after** that, so `/files/...` serves the test's own files.

### CORS

React runs at `http://localhost:5173`, the API at `http://127.0.0.1:8000`. These are **different addresses**, and browsers block calls between them unless the API says "this address is allowed". The allowed list is the setting `FRONTEND_ORIGINS` (card #2).

| Caller | Allowed? |
|---|---|
| `http://localhost:5173` (React) | ✅ |
| `http://evil.example` | ❌ (a test checks this) |

### The health check

| Key | Checks | Today |
|---|---|---|
| `redis` | Redis answers a "ping" (the worker's waiting lines) | `false` — not started yet (card #28) |
| `comfyui` | ComfyUI answers `/system_stats` (Pro video only) | `false` — not installed yet (card #19) |
| `openrouter_key` | the key is in `.env` | `false` — real tests come later |

Each check gives up after **2 seconds**, so the health route never hangs.

---

## 4. Words you need

**Route**
One address + one method. `@router.get("/prices")` means: when someone asks `GET /api/prices`, run the function below.

**Path parameter**
`/orders/{order_id}`: the part in `{ }` comes from the address. `/orders/a1b2c3d4` → `order_id = "a1b2c3d4"`.

**`Depends(get_session)`**
"FastAPI, please give this function a database session, and close it after the request." (`get_session` is in `app/db.py`, card #3.)

**`response_model=OrderOut`**
FastAPI checks the answer has this shape, and shows the shape on `/docs`.

**`HTTPException(status_code=404, detail="Order not found")`**
Stop and answer with this error code and message.

**HTTP status codes**

| Code | Meaning |
|---|---|
| 200 | OK |
| 202 | "Accepted, working on it" (cards #26, #27) |
| 404 | not found |
| 409 | not allowed at this step (card #5) |

**`/docs`**
A page FastAPI makes by itself from the routes and schemas. You can try every route there.

**Lifespan**
Code that runs once when the server starts, and once when it stops. We make missing tables at start.

---

## 5. Try it yourself

```bash
# 1. Start the API (stop it with Ctrl+C)
.venv/bin/uvicorn app.main:app --reload --port 8000

# 2. In your browser:
#    http://127.0.0.1:8000/docs          → open "GET /api/prices" → "Try it out" → "Execute"
#    http://127.0.0.1:8000/api/health

# 3. Or in another terminal:
curl http://127.0.0.1:8000/api/prices
curl http://127.0.0.1:8000/api/orders/nope1234      # {"detail":"Order not found"}

# 4. The tests
.venv/bin/pytest tests/test_api.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_api.py` | import error (expected) |
| All tests pass after | `pytest -q` | `241 passed` |
| **A real server** | `uvicorn app.main:app`, then `curl` | `/api/prices` → the price list; `/api/health` → all `false` (true today); unknown order → 404; `/docs` → 200 |
| The routes on `/docs` | `/openapi.json` | `/api/orders/{order_id}`, `/api/prices`, `/api/health` |

Starting the real server also made the tables in your **dev** database `ekattor` (the lifespan step).

---

## 7. Different from the plan

1. **`create_app()`** builds the app, so tests get a fresh one with their own storage folder.
2. **`ResultOut` has `version` and `url` only.** The spec's `changes` text is left out for now: results do not store it yet. It is easy to add later.
3. **`OrderOut` also has `place`**, so React knows the shape of the preview and result.
4. **The health checks have a 2-second limit**, and a test checks they return `false` quickly when nothing runs.
5. **CORS is also tested for a refused address**, not only the allowed one.

---

## 8. What you learned

1. A **route** is a small function with an address. FastAPI turns its answer into JSON.
2. **Schemas** check every answer and draw the `/docs` page for React.
3. **CORS** is a browser rule. The API must list which addresses may call it.

## Next card

**#26 — API: create order and upload photos.** `POST /api/orders`: Rina uploads her photo and picks her options. The total price is saved, and the director's questions start.
