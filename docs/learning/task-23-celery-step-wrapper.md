# Task 23 — Celery app and safe step wrapper

Card: `kanban-md show 23` · Date: 12 Dec 2026 · Status: done

## In short

- New file [app/worker.py](../../app/worker.py): the **Celery app** (the background worker) and **`run_step`**, the one safe wrapper that **every background job** goes through.
- `run_step` sets **busy**, runs the job, saves the **next status**, turns any error into **simple words** for her, and **always** clears busy, even after a crash.
- The jobs themselves (ask questions, preview, result) come in card #24.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/worker.py](../../app/worker.py) | new | `celery_app`, `run_step`, `forget_unsaved_changes`. **Read this first.** | 115 |
| [tests/test_worker.py](../../tests/test_worker.py) | new | 9 tests (no Redis needed) | 146 |

---

## 2. Why a worker at all

Making questions takes seconds. A video takes minutes. The API must answer **at once** (card #25), or the app feels frozen. So:

```
React ──POST /answers──▶ API: save the answers, put a job in the line, answer "202, working on it" at once
                               │
                               ▼
                         Redis (the waiting line, "queue")
                               │
                               ▼
                         worker: takes the job → run_step(...) → the result maker
                               │
React asks every 2 s ──GET /orders/a1b2c3d4──▶ API: "busy, Making your preview, 70%"
```

| Word | What it is |
|---|---|
| **Celery** | the Python library for background jobs |
| **Redis** | a fast little database that holds the waiting lines |
| **queue** | one waiting line. We have 2: `ai` and `video` (card #24) |
| **worker** | a separate program that takes jobs from a line and does them |

---

## 3. The flow, step by step: `run_step`

```
run_step("a1b2c3d4", make_the_preview, "Making your preview")
   │
   │ 1. load the order             missing? → log a warning, stop
   │ 2. busy = True, error = None, step text "Making your preview", progress 0   → SAVE
   │        (from now on, a second click gets 409 — card #5)
   │
   │ 3. try:   next_status = work(session, order)        → "waiting_preview_ok"
   │           order.status = next_status
   │
   │    except OpenRouterError  → forget unsaved changes, error = its message, RAISE again
   │                              (so Celery waits and retries — card #24)
   │    except our own errors   → forget unsaved changes, error = its own simple message
   │           (DirectorError, VideoError, TextDrawError)
   │    except anything else    → forget unsaved changes, error = "Something went wrong. Please try again."
   │                              + the full details in the worker's log
   │
   │ 4. finally (ALWAYS):  busy = False  → SAVE
   ▼
```

**What she sees in each case:**

| What happened | `status` | `busy` | `error` |
|---|---|---|---|
| Worked | moves on, e.g. `waiting_preview_ok` | False | none |
| The director failed twice | stays | False | "The director could not plan this. Please try again." |
| ComfyUI is off | stays | False | "Video maker is not running. Start ComfyUI, then try again." |
| No internet | stays | False | "The AI service did not answer. Please try again." (Celery retries) |
| A bug (KeyError) | stays | False | "Something went wrong. Please try again." |

Then she can press **Try again** (card #27). The parts already saved are reused (card #22).

---

## 4. The main part explained

### `try / except / finally`

```python
try:
    next_status = work(session, order)     # this may fail
except SIMPLE_ERRORS as error:
    order.error = str(error)               # only if it failed with one of these
finally:
    order.busy = False                     # ALWAYS, worked or failed
```

`finally` is the key to "never stuck busy". Even an error we did not expect still passes through it.

### `raise` with nothing after it

Inside `except OpenRouterError`, `raise` passes the **same** error on, after we saved the message. `finally` still runs first, so busy is cleared before Celery sees the error.

### `forget_unsaved_changes`: rollback

If a job changed the order and then crashed, the half-done changes must not be saved. `session.rollback()` throws away everything **not yet committed**, and `session.refresh(order)` reads the order again from the database.

Things the job **already committed** stay: for example shot 1 in card #22. That is what makes "Try again" cheap.

### Passing a function as a parameter

```python
def make_the_preview(session, order):
    result_maker.make_preview(session, order)
    return "waiting_preview_ok"

run_step("a1b2c3d4", make_the_preview, "Making your preview")
```

`run_step` does not know what the job is. It just calls `work(session, order)`. Card #24 writes one small `work` function per job.

### The 3 Celery settings

| Setting | Meaning |
|---|---|
| `task_default_queue = "ai"` | jobs go to the `ai` line unless we say `video` |
| `task_acks_late = True` | a job counts as done only when it **finishes**. If the worker crashes, the job goes back in the line. |
| `worker_prefetch_multiplier = 1` | a worker takes one job at a time, so a long video does not block jobs waiting behind it |

---

## 5. Words you need

**Background job**
Work done by another program while the API answers at once.

**Rollback**
Throw away changes that were not committed (saved) yet.

**Logging (`log.exception`)**
Writes a message **and** the full error details into the worker's log. She never sees it; you read it to fix the bug.

---

## 6. Try it yourself

```bash
.venv/bin/pytest tests/test_worker.py -v

# See run_step catch a bug (the error details are printed, the order is not stuck)
.venv/bin/python -c "
from app.db import new_session, create_tables
from app.models import Order
from app import worker
create_tables()
with new_session() as session:
    order = Order(output_type='image', category='food', place='story')
    session.add(order); session.commit(); order_id = order.id
def broken(session, order):
    raise KeyError('a bug')
worker.run_step(order_id, broken, 'Working')
with new_session() as session:
    order = session.get(Order, order_id)
    print('busy:', order.busy, '| error:', order.error)"
```

The second command uses your **dev** database (`ekattor`) and adds one test order to it.

---

## 7. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_worker.py` | import error (expected) |
| All tests pass after | `pytest -q` | `219 passed` |

Redis is not running on this Mac right now. These tests do not need it: they call `run_step` directly, like a worker would. Card #24 tests the Celery jobs in "eager" mode, which also needs no Redis. Card #28 starts Redis for the real run.

---

## 8. Different from the plan

1. **`forget_unsaved_changes`** (rollback + refresh) is new. Without it, a crash could leave the order half changed. A test checks this.
2. **`TextDrawError`** (card #13) is in the list of errors with their own simple message, so a missing Bangla setting gets a clear message instead of "Something went wrong".
3. A missing order is **logged and skipped**, not a crash.

---

## 9. What you learned

1. Slow work goes to a **worker**; the API answers at once.
2. **`finally`** guarantees clean-up: an order is never stuck busy.
3. **Rollback** half-done changes on error, but **keep committed parts** for a cheap retry.

## Next card

**#24 — Celery tasks, queues and retry.** The 3 jobs (questions, preview, result), sending them to the right line, and "Try again".
