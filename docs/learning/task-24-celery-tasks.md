# Task 24 — Celery tasks, queues and retry

Card: `kanban-md show 24` · Date: 12 Dec 2026 · Status: done

## In short

- [app/worker.py](../../app/worker.py) now has the **3 background jobs**: ask the questions, make the preview, make the result.
- `send()` puts a job in the right **waiting line**: a Pro video result goes to `video` (one at a time); everything else to `ai`.
- `retry()` is **"Try again"**: it runs the job for the order's current step again. Finished parts are reused (card #22).
- **No internet?** Celery tries again by itself, 2 more times, before showing her the error.
- New field on the order: **`pending_changes`**, her typed change, so a retry never forgets it.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/worker.py](../../app/worker.py) | changed | 3 work functions, 3 Celery jobs, `run_with_network_retry`, `send`, `retry`. **Read this first.** | 244 |
| [app/models.py](../../app/models.py) | changed | `Order.pending_changes` | — |
| [tests/test_worker.py](../../tests/test_worker.py) | changed | 11 new tests (20 in total) | 343 |

---

## 2. The flow, step by step

### 2a. The 3 jobs

Each job takes **only the order id**, and goes through `run_step` (card #23).

| Job | Starts at status | Does | Ends at status |
|---|---|---|---|
| `ask_questions_task` | `asking` | `director.ask_questions` → saves `order.questions` | `waiting_answers` |
| `preview_task` | `making_preview` | `result_maker.make_preview(changes = order.pending_changes)` | `waiting_preview_ok` |
| `make_result_task` | `making_result` | image first time: `write_plan`; an edit: `apply_changes`; then `make_result` | `done` |

### 2b. Rina's Reel, from "See preview" to the video

```
API (card #27): order.status = "making_preview"
                send(session, preview_task, order)
                    │ busy = True, saved            ← a fast double click now gets 409
                    │ which line? preview → "ai"
                    ▼
Redis line "ai" ──▶ worker: preview_task("a1b2c3d4")
                    │ run_with_network_retry → run_step → preview_work
                    │     make_preview(..., changes=None)
                    │     pending_changes = None
                    ▼   status → "waiting_preview_ok", busy = False

She types "use roses instead":
API: order.pending_changes = "use roses instead", status = "making_preview", send(preview_task)
                    ▼   the job reads the change from the ORDER, makes preview 2, clears it

She approves:
API: status = "making_result", send(make_result_task)
                    │ which line? result + quality "pro" → "video" (one at a time) ; Standard → "ai"
                    ▼   result_work → make_result → status "done", version 1
```

### 2c. When the internet fails

```
make_result_task("a1b2c3d4")
   │ run_with_network_retry
   │     run_step → OpenRouterError ("The AI service did not answer...")
   │         run_step saved the error, busy = False, and raised it again (card #23)
   │     → job.retry(countdown = 10 s)      Celery puts the job back in the line
   ▼
10 s later: the same job again → works → status "done", error cleared
```

| Try | Internet | What happens |
|---|---|---|
| 1 | ❌ | error saved, retry in 10 s |
| 2 | ❌ | error saved, retry in 10 s |
| 3 | ✅ | done; the error is cleared |
| (if 3 also fails) | ❌ | Celery stops. She sees the error and can press **Try again** (`retry()`). |

A test does exactly rows 1–3 (with no real waiting).

---

## 3. The main part explained

### Why `pending_changes` is on the order

If her change ("use roses instead") were only passed along with the job, a failure would lose it. "Try again" would then send the job **without** the change, and the preview job would write a **fresh** plan, quietly dropping her request.

On the order, the change stays until a job **finishes** with it. So `retry()` needs no extra information. It just looks at `order.status`:

```python
JOB_FOR_STATUS = {
    "asking": ask_questions_task,
    "making_preview": preview_task,
    "making_result": make_result_task,
}
```

### Which line (queue)

| Job | Line | Why |
|---|---|---|
| Pro video **result** | `video` | AI video uses the Mac's GPU: only 1 at a time (concurrency 1) |
| everything else, even a Pro **preview** | `ai` | pictures and text calls: 4 at a time is fine |

### `@celery_app.task(bind=True, max_retries=2)`

| Part | Meaning |
|---|---|
| `@celery_app.task` | turns a normal function into a job a worker can run |
| `bind=True` | the job gets itself as the first parameter (`job`), so it can call `job.retry(...)` |
| `max_retries=2` | at most 2 more tries after the first |

The `@...` line above a function is called a **decorator**. Celery requires it. You do not need to write your own decorators.

---

## 4. Words you need

**Job / task**
One piece of background work, for one order, in a waiting line.

**`job.apply_async(args=[order_id], queue="video")`**
Put the job in a line. A worker picks it up and runs it.

**Eager mode (tests)**
`task_always_eager = True` makes Celery run a job **at once, inside the test**, instead of sending it to Redis. No Redis, no worker program.

**`yield` in a fixture**
```python
@pytest.fixture
def eager():
    ...turn eager on...
    yield                # the test runs here
    ...turn eager off...
```

**`job is make_result_task`**
`is` checks it is the **same object**: this exact job.

---

## 5. Try it yourself

```bash
.venv/bin/pytest tests/test_worker.py -v
```

The real worker program starts in card #28 (`dev.sh`), with Redis.

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_worker.py -q` | 11 failed (expected) |
| First run of the new code | `pytest -q` | 6 errors: the test fixture could not reset a Celery setting (section 7) |
| After the fix | `pytest -q` | `230 passed` |

**Not tested for real yet:** a real worker program with Redis. That is card #28.

---

## 7. Different from the plan

1. **`Order.pending_changes`** (section 3). The plan passed `changes` as a job parameter, which "Try again" would lose.
2. **Every job takes only `order_id`**, so `retry()` is just "look up the status → send that job".
3. **`send(session, job, order)`** saves `busy = True` **before** the job is in the line.
4. **The retry is written out** (`run_with_network_retry` with `job.retry`) instead of Celery's `autoretry_for` setting. It is easier to read, and the wait time is a constant you can see (`RETRY_WAIT_SECONDS = 10`).
5. **The test fixture for eager mode** is a plain on/off with `yield`. `monkeypatch` could not reset Celery's setting afterwards.

---

## 8. What you learned

1. **Celery jobs** take a small id, not big data. They read the rest from the database.
2. Keep anything a retry needs **in the database** (`pending_changes`), not only in the job's parameters.
3. Two **lines** keep slow GPU work from blocking quick work.

## Next card

**#25 — API: app setup, order view, prices, health.** The first web API you can open in the browser: `http://127.0.0.1:8000/docs`.
