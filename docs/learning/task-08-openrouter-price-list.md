# Task 8 — OpenRouter: price list with a 1-day copy

Card: `kanban-md show 8` · Date: 12 Dec 2026 · Status: done

## In short

- New function `get_prices()` in [app/services/openrouter.py](../../app/services/openrouter.py): the price of **every OpenRouter model** (529 today), in US dollars per token.
- It downloads the list **at most once a day** and keeps a copy in `storage/prices.json`. This is called a **cache**.
- If the internet is down, it uses the old copy instead of failing.

Who uses it: card #15 (`estimate_cost`, the owner's helper to set the credit prices). Customers never wait for it.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/services/openrouter.py](../../app/services/openrouter.py) | changed | `get_prices()` and 4 small helpers, at the end of the file. **Read this first.** | 428 |
| [tests/test_openrouter.py](../../tests/test_openrouter.py) | changed | 6 new tests | 383 |
| task-06 and task-07 notes | changed | Fixed their code links again (the code moved down) | — |

---

## 2. The flow, step by step

```
get_prices()
   │
   │ 1. Is there a copy in storage/prices.json, less than 24 hours old?
   │       yes → read it and return.   (0.001 seconds, no internet)
   │       no  ↓
   │
   │ 2. download_prices()
   │       get_model_list("/models")                         → 470 text models
   │       get_model_list("/models?output_modalities=image") →  59 image models
   │       for each model: keep 3 prices, turned from text into numbers (to_number)
   │
   │ 3. Did the download fail?
   │       yes, and an old copy exists → return the old copy
   │       yes, and no copy            → OpenRouterError
   │
   │ 4. Save the new copy to storage/prices.json
   ▼
return {"google/gemini-3.1-flash-lite": {"prompt": 2.5e-07, "completion": 1.5e-06, "image_output": 0}, ...}
```

**Real example from today** (12 Dec 2026):

| Call | What happened | Time |
|---|---|---|
| 1st | Downloaded both lists, saved the copy | 0.47 s |
| 2nd, a moment later | Read the copy | 0.001 s |
| Tomorrow | The copy is 24 hours old, so it downloads again | about 0.5 s |

Each function above is in [openrouter.py](../../app/services/openrouter.py), in the section "Card #8: get_prices()". Search for the name in your editor (Cmd+F).

---

## 3. The main part explained

### The 3 prices we keep

| Key | Meaning | Gemini 3.1 Flash Lite | Flux 3 Klein |
|---|---|---|---|
| `prompt` | $ per **input** token (what we send) | 0.00000025 | 0 |
| `completion` | $ per **output** token (what it writes) | 0.0000015 | 0 |
| `image_output` | $ per **picture** token | 0 | 0.0000019 |

**Watch out:** there is **no "price per picture"** in this list. A Flux picture is thousands of tokens, so `0.0000019` per token became **$0.014** per picture in your real model-lab test. The real cost of each picture always comes from `usage.cost` (card #7). Use this list only to compare models.

### The 1-day rule

```python
PRICES_MAX_AGE = 24 * 60 * 60        # 86,400 seconds = 1 day

if copy_path.exists() and file_age_in_seconds(copy_path) < PRICES_MAX_AGE:
    return json.loads(copy_path.read_text())
```

`file_age_in_seconds` = now − the time the file was last changed.

---

## 4. Words you need

**Cache**
A saved copy of something slow to get, so next time you read the copy instead.

**Timestamp (`st_mtime`, `time.time()`)**
A time written as "seconds since 1 January 1970". Subtracting two of them gives seconds between them.
```python
time.time()                       # 1797043200.5  (now)
path.stat().st_mtime              # 1797040000.0  (file last changed)
time.time() - path.stat().st_mtime   # 3200.5 seconds = about 53 minutes ago
```

**`json.dumps` / `json.loads`**
`dumps`: dict → JSON text (to save in a file). `loads`: JSON text → dict (to read it back).
```python
copy_path.write_text(json.dumps(prices, indent=2))   # indent=2 makes the file easy to read
prices = json.loads(copy_path.read_text())
```

**`raise` inside `except` (again)**
```python
except OpenRouterError:
    if copy_path.exists():
        return ...          # we have a plan B
    raise                   # no plan B: pass the same error on
```

**Public API**
Some addresses need no key. The model lists are public, so `get_model_list` sends no key.

---

## 5. Try it yourself

```bash
# 1. Run the tests
.venv/bin/pytest tests/test_openrouter.py -v

# 2. A REAL download (free, no key needed). It saves storage/prices.json.
.venv/bin/python -c "
from app.services.openrouter import get_prices
prices = get_prices()
print(len(prices), 'models')
print(prices['google/gemini-3.8-flash'])"

# 3. Look at the saved copy
head -20 storage/prices.json
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_openrouter.py -q` | `6 failed, 16 passed` (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `60 passed` |
| **Real download** (public, free) | step 2 above, into a temp folder | 529 models; 0.47 s first, 0.001 s from the copy |

---

## 7. Different from the plan

1. The plan wanted `{"prompt", "completion", "image"}` with a price per picture. OpenRouter's list has **no per-picture price**, only `image_output` per token. So I keep the real `image_output` number and do not guess. Card #15 must use real costs from model-lab or `usage.cost` for pictures.
2. Plan B: if the download fails but an old copy exists, use the old copy (one extra test).
3. **Code links in the notes:** the links still point to a line number. When code above a function grows, the link lands a bit early. Search for the function name to find it exactly. This note names the section instead.

---

## 8. What you learned

1. A **cache** makes a slow thing fast: download once, read the copy many times.
2. Compare **file age** with `time.time() - path.stat().st_mtime`.
3. Always have a **plan B** for outside services: an old copy is better than an error.

## Next card

**#9 — Director data shapes (Question, Plan).** You will describe the director's questions and plans with Pydantic classes.
