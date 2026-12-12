# Task 9 — Director data shapes (Question, Plan)

Card: `kanban-md show 9` · Date: 12 Dec 2026 · Status: done

> **Moved in card #11:** the shapes and `check_questions()` now live in `app/services/director_shapes.py` (was `director.py`). `director.py` now holds the director's 4 AI jobs. See the task-11 note.

## In short

- New file [app/services/director_shapes.py](../../app/services/director_shapes.py) with **6 shapes** (Pydantic classes): `Question`, `QuestionList`, `TextItem`, `Picture`, `Shot`, `Plan`.
- A shape says exactly what the AI director's answer must look like. If the AI sends something wrong, it is **caught at once**.
- No AI runs yet. Cards #10 (fake director) and #11 (real director) fill these shapes.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/director_shapes.py](../../app/services/director_shapes.py) | new | The 6 shapes. **Read this first.** | 86 |
| [tests/test_director.py](../../tests/test_director.py) | new | 14 tests | 123 |

---

## 2. The flow, step by step

Where these shapes sit in the order:

```
Rina's photo + words
   │
   ▼
director asks the AI (card #11) ── AI answers JSON text ──▶ chat_json() turns it into a dict (card #6)
   │
   ▼
QuestionList.model_validate(dict)          ◀── THIS CARD: check the shape
   │      ok    → a list of Question objects → React draws chips, toggles, text boxes
   │      wrong → ValidationError → the director asks the AI once more (card #11)
   ▼
Rina answers
   │
   ▼
director asks the AI for the plan ── dict ──▶ Plan.model_validate(dict)   ◀── THIS CARD
   │
   ▼
Plan.pictures → image model (card #7)      Plan.shots → video engine (card #18)
Plan.texts    → text drawer (card #13)     Plan.music → FFmpeg (card #17)
```

**A real example.** The AI sends this text for Rina's attar:

```json
{"questions": [
  {"id": "q1", "text": "Where should the bottle be?", "type": "choice",
   "options": ["Gold studio", "Roses", "Moon night"], "default": "Gold studio"},
  {"id": "q2", "text": "Show the old price crossed out?", "type": "yesno", "default": true}
]}
```

| Step | What happens | Result |
|---|---|---|
| 1 | `chat_json` turns the text into a dict | `{"questions": [...]}` |
| 2 | `QuestionList.model_validate(dict)` | 2 `Question` objects |
| 3 | `question_list.questions[0].options` | `["Gold studio", "Roses", "Moon night"]` |

If the AI wrote `"type": "slider"`, step 2 stops with `ValidationError`, because `slider` is not one of the 5 types.

---

## 3. The main part explained

### The 6 shapes

| Shape | What it is | Example |
|---|---|---|
| `Question` | One question for Rina | "Where should the bottle be?" with 3 chips |
| `QuestionList` | The AI's whole answer: a wrapper around the questions | `{"questions": [...]}` |
| `TextItem` | One line of text **our code** draws (never the AI) | "Eid offer 30% off", bottom, size 56 |
| `Picture` | One picture the image model makes | "The same bottle on a gold table" |
| `Shot` | One moving clip of a Pro video, starting from a picture | starts from `p1`, "slow push in", 5 s |
| `Plan` | The whole plan | 2 pictures + 2 shots + 1 text + music |

### The 5 question types

| `type` | React shows | `default` looks like |
|---|---|---|
| `choice` | chips, pick one | `"Gold studio"` |
| `multi` | chips, pick many | `["Roses", "Gold"]` |
| `yesno` | a toggle | `True` |
| `text` | a small text box | `""` |
| `photo` | an upload button | `None` (she can always skip) |

### Required or optional?

| Written as | Means | Example |
|---|---|---|
| `text: str` | **required**: the AI must send it | `Question.text` |
| `options: list[str] = []` | optional, starts as an empty list | a `text` question has no options |
| `default: ... = None` | optional, starts empty | a `photo` question has no default |
| `music: bool` | **required** | the AI must always say yes or no |

---

## 4. Words you need

**Pydantic `BaseModel`**
A class that **checks** its data when it is made. Wrong data → `ValidationError` at once.
```python
Question(id="q1", text="?", type="slider")     # ValidationError: type must be one of 5
```
(Compare with card #32: `table=True` classes do **not** check like this.)

**`model_validate(dict)`**
Turn a dict (from JSON) into a checked object, including everything inside it.
```python
plan = Plan.model_validate({"plan_text": "...", "pictures": [{"id": "p1", "prompt": "..."}], "music": True})
plan.pictures[0].prompt
```

**`Literal[...]`**
Only these exact values are allowed (you saw it in card #34 too).

**`str | list[str] | bool | None`**
"Any one of these types". The `default` of a question can be a word, a list of words, True/False, or nothing.

**Type change (coercion)**
Pydantic turns `"5"` into `5.0` when the field is a `float`. Handy, because AI answers are not always exact.

**`options: list[str] = []`**
In normal Python, a list as a default is shared by all objects (a classic bug). Pydantic makes a **new** list for each object, so it is safe here.

---

## 5. Try it yourself

```bash
.venv/bin/python -c "
from app.services.director_shapes import Question, Plan
q = Question(id='q1', text='Where should the bottle be?', type='choice', options=['Gold studio', 'Roses'], default='Roses')
print(q)
print(Plan.model_json_schema()['required'])     # the fields the AI must always send
Question(id='q1', text='?', type='slider')      # see the error
"

.venv/bin/pytest tests/test_director.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_director.py -q` | import error (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `73 passed` |
| The JSON schema for the AI | `QuestionList.model_json_schema()` | required: `id`, `text`, `type` |

---

## 7. Different from the plan

1. A 6th shape, **`QuestionList`**. The AI's JSON answer must be one object, not a bare list, so the questions need a wrapper.
2. A warning for card #11, written on its card: `chat_json` asks for a **strict** schema, and strict mode needs **every** field in `required`. Pydantic leaves fields with defaults out (for example `options`, `default`, `shots`). Card #11 must fix the schema or turn strict off, and test with one real call.
3. 12 extra tests (14 in total; the card asked for 2).

---

## 8. What you learned

1. **Never trust outside data.** A Pydantic shape checks the AI's answer before the rest of the app uses it.
2. `model_validate` checks a whole nested dict at once: the plan, every picture and every shot inside it.
3. Required vs optional is just "has a default or not".

## Next card

**#10 — Fake director for $0 testing.** A director with fixed questions and plans, so the whole flow can run with no AI and no cost.
