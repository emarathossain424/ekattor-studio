# Task 11 — Real director with prompt files

Card: `kanban-md show 11` · Date: 12 Dec 2026 · Status: done (fake-tested; real AI not tested yet)

## In short

- [app/services/director.py](../../app/services/director.py) now has the director's **4 real jobs**: ask questions, write the plan, write an image prompt, apply a change.
- The AI's instructions are **plain text files** in [prompts/](../../prompts/). You can improve them without touching Python.
- If the AI answers badly, the director **asks once more**. If it is bad again, questions fall back to **hand-made questions** ([fallback_questions.py](../../app/services/fallback_questions.py)), and other jobs stop with a simple error.
- `DIRECTOR_ENGINE=fake` (the default) still uses the fake director from card #10. `openrouter` uses the real AI.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/director.py](../../app/services/director.py) | **rewritten** | The 4 jobs, the "ask once more" loop, the prompt filling. **Read this first.** | 182 |
| [app/services/director_shapes.py](../../app/services/director_shapes.py) | moved | The shapes and `check_questions()` (was `director.py`), plus a new `ImagePrompt` shape | 145 |
| [app/services/fallback_questions.py](../../app/services/fallback_questions.py) | new | Hand-made questions: perfume, clothing, food, other | 84 |
| [prompts/ask_questions.txt](../../prompts/ask_questions.txt) | new | Instructions: how to ask the questions | 39 |
| [prompts/write_plan.txt](../../prompts/write_plan.txt) | new | Instructions: how to write the plan | 45 |
| [prompts/image_prompt.txt](../../prompts/image_prompt.txt) | new | Instructions: how to write one image prompt | 27 |
| [prompts/apply_changes.txt](../../prompts/apply_changes.txt) | new | Instructions: how to change a plan | 28 |
| [app/services/openrouter.py](../../app/services/openrouter.py) | changed | `chat_json` has a new `strict` setting | — |
| [app/services/fake_ai.py](../../app/services/fake_ai.py) | changed | imports the shapes from the new file | — |
| [tests/test_director.py](../../tests/test_director.py), [tests/test_openrouter.py](../../tests/test_openrouter.py) | changed | 18 new tests | — |

---

## 2. The flow, step by step

### 2a. `ask_questions` for Rina's Reel (order `a1b2c3d4`)

```
ask_questions(order, photos)
   │
   │ DIRECTOR_ENGINE == "fake"?  → fake_ai.ask_questions()  (cost 0, done)
   ▼
order_values(order)      → {"product_name": "Rose Attar", "category": "perfume", "place": "reel", ...}
   │
   ▼  try 1 of 2
ask_once("ask_questions", values, photos, QuestionList)
   │  1. load_prompt("ask_questions")       → the text of prompts/ask_questions.txt
   │  2. fill_prompt(text, values)          → "Category: {category}" becomes "Category: perfume"
   │  3. openrouter.chat_json(... strict=False)   (card #6)
   │       not JSON?          → return (None, 0)
   │  4. QuestionList.model_validate(answer)      (card #9)
   │       wrong shape?       → return (None, cost)
   │  5. return (question list, cost)
   ▼
good shape AND check_questions() passes?   (card #10)
   │   yes → return the questions
   │   no  → try 2 of 2 (the same steps)
   ▼
bad twice → fallback_questions.for_category("perfume", is_video=True)
```

**Real example:**

| Try | The AI answered | Result |
|---|---|---|
| 1 | `{"wrong": 1}` | wrong shape → ask once more |
| 2 | 5 good questions | ✅ Rina sees them. Cost = both tries. |

| Try | The AI answered | Result |
|---|---|---|
| 1 | "Sure! Here are some questions..." (not JSON) | ask once more |
| 2 | only 2 questions | breaks rule 1 → use the hand-made perfume questions |

### 2b. The other 3 jobs

`write_plan`, `write_image_prompt` and `apply_changes` use `ask_with_one_more_try()`: the same 2 tries, but **no fallback**. Bad twice → `DirectorError("The director could not plan this. Please try again.")`. There is no safe hand-made plan for a product the code has never seen.

### 2c. Which errors are retried where

| Problem | Example | Who retries |
|---|---|---|
| Not JSON | "Sure! Here are..." | the director, once (`BadAnswerError`) |
| Wrong shape | `"type": "slider"` | the director, once (`ValidationError`) |
| Breaks the question rules | 2 questions | the director, once (`check_questions`) |
| No internet, server error | error 500 | **not** the director. Celery waits and retries (card #24). |

---

## 3. The main part explained

### Prompt files and slots

A prompt file is plain text with `{slots}`:

```
- Product name: {product_name}
- Category: {category}
```

`fill_prompt()` replaces each slot with the order's value:

```python
values = {"product_name": "Rose Attar", "category": "perfume"}
fill_prompt("- Product name: {product_name}", values)     # "- Product name: Rose Attar"
```

**The slots you can use** (from `order_values()`): `product_name`, `description`, `category`, `occasion`, `place`, `output_type`, `quality`, `length_seconds`, `answers`, `changes`, `plan`.

**Rule:** never write `{` or `}` in a prompt file except for a slot. A test (`test_every_prompt_file_fills_with_no_slot_left`) catches a slot we do not fill.

### What the prompts tell the AI

| Rule | Why |
|---|---|
| Keep the product exactly as in the photo | Green strawberries must stay green (D47) |
| Never put text inside AI pictures | Our code draws text, so Bangla stays correct (D42) |
| Never invent a price or offer | Ask instead (D43) |
| Never ask about length or quality | Those change the price, which is fixed (D68) |
| Photo questions only for videos, naming the angle | D64 |
| Exact picture and shot counts per length | Same as the fake director (card #10) |
| When changing a plan, copy unchanged parts word for word | Unchanged parts are reused for free (card #4) |

### `strict=False`

Card #9 found that a "strict" JSON shape needs every field marked as required, and our shapes have optional fields. The simplest fix: the director sends `strict=False`. The AI still gets the shape, and **Pydantic checks** the answer. A bad one gets one more try.

---

## 4. Words you need

**Circular import**
File A imports file B, and file B imports file A. Python fails, because one of them is only half-loaded.
```
director.py ──imports──▶ fake_ai.py ──imports──▶ director.py   ✗
```
Fix used here: put the shared shapes in a third file that imports neither.
```
director.py ──▶ fake_ai.py ──▶ director_shapes.py
director.py ─────────────────▶ director_shapes.py               ✓ (no circle)
```

**`for attempt in range(TRIES):`**
Repeat at most `TRIES` times (here 2). `return` inside the loop ends it early on success.

**`monkeypatch.setattr(openrouter, "chat_json", fake.chat_json)`**
In a test, replace the real `chat_json` with our fake one. The director calls `openrouter.chat_json(...)`, so it gets the fake.

**`a if condition else b`**
A short `if` inside one line. Used in `order_values`:
```python
"quality": order.quality or "(not a video)",                          # a or b (card #34)
"plan": plan.model_dump_json(indent=2) if plan else "(none)",         # if there is a plan, its JSON; else "(none)"
```

**`"\n".join(lines)`**
Joins a list of lines into one text, with a new line between them.

---

## 5. Try it yourself

```bash
# 1. Read a prompt file, filled with a real order
.venv/bin/python -c "
from app.models import Order
from app.services import director
order = Order(output_type='video', quality='standard', length_seconds=10, product_name='Rose Attar', category='perfume', place='reel')
values = director.order_values(order, changes=None, plan=None)
print(director.fill_prompt(director.load_prompt('ask_questions'), values))"

# 2. See the hand-made questions for food (video)
.venv/bin/python -c "
from app.services.fallback_questions import for_category
for q in for_category('food', True): print(q.id, q.type, q.text)"

# 3. Run the tests
.venv/bin/pytest tests/test_director.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_director.py -q` | import error (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `108 passed` |
| Every hand-made set passes the rules | `test_every_fallback_set_passes_the_check` | 4 categories × image/video |
| Every prompt file fills with no slot left | `test_every_prompt_file_fills_with_no_slot_left` | 4 files |

**Not tested for real yet (on purpose):** no real OpenRouter call. Every test uses a fake `chat_json`. The real test of the prompts comes after all cards are done. Then check:
1. Does Gemini follow the shape with `strict=False`?
2. Are the questions sensible?
3. Does the plan keep the product the same?

---

## 7. Different from the plan

1. **New file `director_shapes.py`.** The shapes and `check_questions()` moved out of `director.py` to avoid a circular import. The task-09 and task-10 notes say so at the top.
2. **`chat_json(strict=...)`**, and the director uses `strict=False` (see section 3).
3. **New shape `ImagePrompt`**, because the AI's JSON answer must be an object: `{"prompt": "..."}`.
4. **Slots are filled with `replace()`**, not `str.format()`. `format()` breaks on any other `{` in the text. `replace()` only touches the slots we know.
5. A bad answer that is **not JSON counts as cost 0**, because OpenRouter's cost is lost when the text cannot be read. The real cost is a little higher. Real costs per order are checked later.

---

## 8. What you learned

1. **Instructions in text files** are easy to improve: change the words, not the code.
2. **Ask once more, then fall back:** a bad AI answer should not break Rina's order.
3. **Know which problem is whose:** bad answers are retried by the director, network problems by Celery.

## Next card

**#12 — Image maker.** One function makes an image with OpenRouter, or with a free fake, and upgrades her photo.
