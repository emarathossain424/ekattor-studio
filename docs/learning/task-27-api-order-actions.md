# Task 27 — API: answers, preview, edits, retry

Card: `kanban-md show 27` · Date: 12 Dec 2026 · Status: done

## In short

- The last 4 API routes. They **move an order on**: send answers, approve or change the preview, edit the result, and "Try again".
- With them, the **whole customer journey works** through the API: upload → questions → (preview) → result → edits. Two tests walk the whole way, for an image ad and for a video.
- **Credits are taken exactly as decided** (D69): at Next, See preview and Generate, they add up to the total she saw. Changes are **extra**. "Try again" takes **nothing**.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/routes/orders.py](../../app/routes/orders.py) | changed | 4 routes and 4 helpers. **Read this first.** | 416 |
| [app/schemas.py](../../app/schemas.py) | changed | `AnswersIn`, `PreviewIn`, `EditIn` (what React sends) | 149 |
| [app/services/estimator.py](../../app/services/estimator.py) | changed | example price `"edit": 2` ("Change with AI") | — |
| [tests/test_api.py](../../tests/test_api.py) | changed | 14 new tests (40 in total) | 520 |
| [app/db.py](../../app/db.py) | changed | safety guard: tests may only use `*_test` databases (section 3b) | — |
| [tests/test_models.py](../../tests/test_models.py) | changed | 1 test for the guard | — |

---

## 2. The flow, step by step: the whole journey

### Rina's Reel (Standard, 10 s): total 18 credits

```
 React                                API route                     credits taken     job (worker)          status after
 ─────                                ─────────                     ─────────────     ────────────          ────────────
 Upload screen, "Next"           →  POST /api/orders               +1  (director)    ask_questions_task    waiting_answers
 the director asks for a label   →  POST /orders/{id}/photos        0                 —                     waiting_answers
 "See preview"                   →  POST /orders/{id}/answers       +2  (preview)     preview_task          waiting_preview_ok
 "Change: gold cap"   (optional) →  POST /orders/{id}/preview       +2  EXTRA         preview_task          waiting_preview_ok
        {"ok": false, "changes": "gold cap"}
 "Generate"                      →  POST /orders/{id}/preview       +15 (the rest)    make_result_task      done
        {"ok": true, "use_original": [1]}
 "Change with AI: bigger price"  →  POST /orders/{id}/edits         +2  EXTRA         make_result_task      done (version 2)
 (an error happened)             →  POST /orders/{id}/retry          0                 the same job again    the same step
```

Without the optional changes: **1 + 2 + 15 = 18 = total_credits**. A test checks this.

### Rina's image ad: total 11 credits

```
 "Next"      →  POST /api/orders                +1    ask_questions_task   waiting_answers
 "Generate"  →  POST /orders/{id}/answers       +10   make_result_task     done        (no preview for images, D46)
```

**1 + 10 = 11**. A test checks this too.

### Inside one route: `send_answers`

```
send_answers("a1b2c3d4", {"answers": {"q1": "Gold studio"}})
   │ load_order                    → 404 if missing
   │ check_step("answers")         → 409 if busy ("still working") or the wrong step
   │ unknown_question_ids()        → 422 "Unknown questions: q42, q9"
   │ all_answers()                 → an answer for EVERY question:
   │       q1   her answer         "Gold studio"
   │       q2   the default        "Calm and rich"
   │       q6   photo question     her uploaded photo, or "skipped"
   │ after_answers()               → video: making_preview (+2)   image: making_result (+ the rest)
   │ save
   │ send_job(...)                 → 503 if Redis is down (card #26)
   ▼
202 with the order
```

Every action route has the same shape: **load → check → save → send the job → answer 202**.

---

## 3. The main part explained

### What React sends (`schemas.py`)

| Shape | Example |
|---|---|
| `AnswersIn` | `{"answers": {"q1": "Gold studio", "q3": ["The label"], "q4": true}}` |
| `PreviewIn` | `{"ok": true, "use_original": [1]}` or `{"ok": false, "changes": "gold cap"}` |
| `EditIn` | `{"changes": "make the price bigger"}` |

### Her changes wait on the order

Both changes ("gold cap" on the preview, "bigger price" on the result) are saved in **`order.pending_changes`** before the job is sent (card #24). The job reads it, and clears it when it is done. So if the job fails, "Try again" still knows her change.

### "Use my original" (D65)

`PreviewIn.use_original` lists the photo ids where she tapped it. `save_use_original` marks exactly those upgraded copies. Every scene of the video then uses her original photo instead (cards #14, #22).

### "Try again"

| Case | Answer |
|---|---|
| still busy | 409 "We are still working on your order..." |
| no error | 409 "Nothing to try again." |
| error, working step | 202. The same job again (`worker.retry`, card #24), **no credits taken again** |
| Redis still down | 503 |

A test does the real case: Redis down at upload → 503 → Redis back → "Try again" → the questions arrive, and still only 1 credit was taken.

---

## 3b. A dangerous test bug, found and fixed

My first commit for this card had a test that used `monkeypatch.undo()` to "bring Redis back". But `undo()` undoes **every** change in that test, including **conftest.py's safety settings** (the test database, the temp folder, the fake engines). So the rest of that test ran on the **real dev database** `ekattor`.

| What happened | Effect |
|---|---|
| 1st full run | the test found an old test order in the dev database (`d1d117bb`, made by my real-server check in card #26) and moved it on. It passed by luck. |
| Later runs | that order was no longer in an error state → 409 → the test failed |
| Damage | only that one order of mine; no real data exists yet |

**Fixes:**
1. The test now puts back **only** the real `apply_async`, not everything.
2. **A guard in `get_engine()`** ([app/db.py](../../app/db.py)): while pytest runs, any database whose name does not end in `_test` is refused with a clear error. A test checks the guard. So this can never happen again, whatever a test does.

**Also:** my first commit command used `pytest ... | tail -1 && git commit`. A pipe hides pytest's exit code, so the commit went ahead even with a failed test. Now I check the exit code directly before committing.

---

## 4. Words you need

**Request body (JSON)**
The data React sends with a POST. FastAPI checks it against the shape (`AnswersIn`...) and gives a 422 if it does not fit.

**409 Conflict**
"Your request is fine, but not at this step", for example editing before the result is done.

**A full journey test**
A test that does what a customer does, step by step, through the real routes. If it passes, the pieces really fit together.

---

## 5. Try it yourself

```bash
# The whole journey, in tests (eager mode: no Redis needed)
.venv/bin/pytest tests/test_api.py -v -k "full"

# By hand on the real server: card #28 starts Redis and the worker,
# then you can click through it all in http://127.0.0.1:8000/docs
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `pytest tests/test_api.py -q` | 14 failed (expected) |
| First full run | `pytest -q` | `270 passed`, but by luck (section 3b) |
| After the fixes | `pytest -q`, exit code checked | `271 passed` |
| Image ad journey | `test_full_image_ad_flow` | done; paid = total = 11; the result file downloads |
| Video journey | `test_full_video_standard_flow` | done; paid = total = 18; an .mp4 result |

**Not tested yet:** the journey on the real server with a real worker. That is card #28.

---

## 7. Different from the plan

1. **The price list got an example `"edit": 2`** for "Change with AI". There was no edit price yet. The real one comes with the other prices (D73).
2. **`all_answers` keeps an uploaded angle photo**, and writes `"skipped"` if she did not upload one (D64).
3. **"Try again" refuses when there is no error**, so a click on a stale button does nothing harmful.
4. **`use_original` is saved on both "yes" and "change"**, so a new preview after a change also uses her original photo.
5. **A safety guard in `app/db.py`**: tests can never use a non-`_test` database (section 3b).

---

## 8. What you learned

1. Every action route has **one shape**: load → check → save → send → answer.
2. **Count credits where the button is**, and test that they add up to the total.
3. A **full journey test** is the best proof that all the cards fit together.

## Next card

**#28 — Start script and a fake run by hand.** `dev.sh` starts Redis, the 2 workers and the API. Then you click through a whole video order in your browser.
