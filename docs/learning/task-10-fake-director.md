# Task 10 — Fake director for $0 testing

Card: `kanban-md show 10` · Date: 12 Dec 2026 · Status: done

> **Moved in card #11:** the shapes and `check_questions()` now live in `app/services/director_shapes.py` (was `director.py`). `director.py` now holds the director's 4 AI jobs. See the task-11 note.

## In short

- New file [app/services/fake_ai.py](../../app/services/fake_ai.py): a **fake director**. It gives fixed questions and fixed plans, with **no AI and cost 0**.
- Its plans have the **right shape** for each order: image, Standard video or Pro video, and the length (5, 8 or 10 s).
- New function `check_questions()` in [app/services/director_shapes.py](../../app/services/director_shapes.py): the 6 rules every question list must follow before Rina sees it.

**Why a fake:** the whole flow (questions → preview → result) can now run in tests and while learning, without spending money and without internet.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/fake_ai.py](../../app/services/fake_ai.py) | new | The fake director: 4 jobs and 4 small helpers. **Read this first.** | 150 |
| [app/services/director_shapes.py](../../app/services/director_shapes.py) | changed | `check_questions()` at the end, and 4 constants | 143 |
| [tests/test_director.py](../../tests/test_director.py) | changed | 18 new tests; imports moved to the top | 292 |

---

## 2. The flow, step by step

### 2a. Which plan does the fake make?

`write_plan(order, photos)` looks at the order and picks one of 3 small functions:

```
write_plan(order)
   │
   ├── not a video?          → make_image_plan()                    1 picture, no music
   ├── video, quality "pro"? → make_pro_video_plan(length)          1 picture + 1 shot per shot
   └── video, otherwise      → make_standard_video_plan(length)     2 or 3 scene pictures
   │
   └── an ad (image_ad, video_ad)? → add one text line: the product name
```

| Order | Pictures | Shots | Text | Music |
|---|---|---|---|---|
| Image | 1 | — | — | no |
| Image ad | 1 | — | product name | no |
| Standard 5 s | 2 (2.5 s each) | — | — | yes |
| Standard 8 s | 3 (2.67 s each) | — | — | yes |
| Standard 10 s | 3 (3.33 s each) | — | — | yes |
| Pro 5 s | 1 | 1 × 5 s | — | yes |
| Pro 8 s | 2 | 2 × 4 s | — | yes |
| Pro 10 s | 2 | 2 × 5 s | — | yes |

### 2b. An edit: "make the price bigger" vs "use roses instead"

`apply_changes(order, plan, changes, photos)`:

```
plan (version 1)
   │  model_copy(deep=True) → new_plan    (the old plan stays the same: version 1 still uses it)
   │
   ├── the change says "price"? → only the text gets bigger (size 56 → 64)
   │                              pictures stay the same → card #22 can REUSE them for free
   │
   └── any other change         → "(use roses instead)" is added to every picture prompt
                                  pictures are different → they are made again
```

This is the fake version of the money-saving rule from card #4 (one file, many versions).

### 2c. check_questions: the 6 rules

| # | Rule | Example that fails |
|---|---|---|
| 1 | 5 or 6 questions | 4 questions |
| 2 | No empty question text | `"   "` |
| 3 | No repeated ids or texts | two questions with id `q1` |
| 4 | `choice` and `multi` have 2–6 options | a choice with only "Studio" |
| 5 | Every question except `photo` has a default | a yes/no question with `default=None` |
| 6 | `photo` questions only for videos | "Add a close-up" in an image order |

The function checks the rules **in this order** and stops at the first broken one (`return False`). If none is broken, it returns `True`.

Who uses it: card #11. If the real AI's questions fail the check twice, Rina gets the hand-made questions instead.

---

## 3. The main part explained

### The 4 jobs (same as the real director)

| Job | Returns | Fake answer |
|---|---|---|
| `ask_questions(order, photos)` | (list of questions, 0) | 5 questions, plus "add a close-up of the label" for videos |
| `write_image_prompt(order, photos, changes)` | (text, 0) | "Keep the product exactly as in the photo..." + her change |
| `write_plan(order, photos)` | (Plan, 0) | see the table in 2a |
| `apply_changes(order, plan, changes, photos)` | (Plan, 0) | see 2b |

Every job takes the **same inputs** and gives the **same kind of answer** as the real director. So the rest of the app cannot tell the difference. Only the setting `DIRECTOR_ENGINE=fake` decides which one runs (card #11).

---

## 4. Words you need

**Fake**
A stand-in that behaves the same way but does no real work. Tests and learning become free and fast.

**`range(1, n + 1)`**
The numbers from 1 to n.
```python
list(range(1, 4))     # [1, 2, 3]
```

**`f"p{number}"` (an f-string)**
Puts a value inside text.
```python
number = 2
f"p{number}"          # "p2"
```

**`model_copy(deep=True)`**
A full copy of a Pydantic object, **including** everything inside it. Changing the copy does not change the original.
```python
new_plan = plan.model_copy(deep=True)
new_plan.pictures[0].prompt = "roses"      # plan.pictures[0].prompt is still the old prompt
```
Without `deep=True`, both plans would share the same picture objects, and the change would leak into version 1.

**`text.strip()`**
Removes spaces at the start and end. `"   ".strip()` is `""`.

**Constant**
`MIN_QUESTIONS = 5` at the top of the file. One place to change the rule later.

---

## 5. Try it yourself

```bash
.venv/bin/python -c "
from app.models import Order
from app.services import fake_ai
from app.services.director_shapes import check_questions

order = Order(output_type='video', quality='pro', length_seconds=8, category='perfume', place='reel')
questions, cost = fake_ai.ask_questions(order, [])
print(len(questions), 'questions, check passes:', check_questions(questions, is_video=True))

plan, cost = fake_ai.write_plan(order, [])
for shot in plan.shots:
    print(shot.id, shot.seconds, 's')

new_plan, cost = fake_ai.apply_changes(order, plan, 'use roses instead', [])
print(new_plan.pictures[0].prompt)
"

.venv/bin/pytest tests/test_director.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_director.py -q` | import error (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `91 passed` |

---

## 7. Different from the plan

1. **`check_questions()` was built here, not in card #11.** This card's main test is "the fake questions pass the check", so the check had to exist. It is plain rules with no AI. I wrote this on card #11.
2. The rule numbers are **constants** (`MIN_QUESTIONS`, `MAX_QUESTIONS`, `MIN_OPTIONS`, `MAX_OPTIONS`), so they are easy to change later.
3. For a "price" change on a plan with no text, the fake adds a "Price" text line.
4. 16 extra tests (18 in total), for example: every rule of `check_questions`, the seconds add up to the length, and the old plan is not changed by an edit.

---

## 8. What you learned

1. A **fake** with the same inputs and outputs as the real thing lets you build and test everything else for free.
2. Pick the right result with a few clear `if`s and **one small function per case** (image, Standard, Pro).
3. Use `model_copy(deep=True)` before changing a copy, or the change leaks into the original.

## Next card

**#11 — Real director with prompt files.** The director calls the real AI, with instructions kept in `prompts/*.txt`. If the questions fail the check twice, it uses hand-made questions.
