# Task 32 — Order table: new upload screen fields

Card: `kanban-md show 32` · Date: 12 Dec 2026 · Status: done

## In short

- The `Order` table now has every field from the new upload screen (decision D72): product name, product description, category, occasion, place, video length.
- The old `estimated_credits` field is gone. Two new fields count credits: `total_credits` (the price she sees once) and `paid_credits` (what was taken so far).
- `description` is now **optional**. Before, it was required ("30–40 words").

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/models.py](../../app/models.py) | changed | New fields in `Order`. **Read this first.** | 79 |
| [tests/test_models.py](../../tests/test_models.py) | changed | `make_order()` uses the new fields, and 4 new tests | 147 |

---

## 2. The main part explained

### The new fields ([app/models.py:35-48](../../app/models.py#L35-L48))

| Field | Type | Required? | Example | Why |
|---|---|---|---|---|
| `campaign_id` | text | no | `None` | Links the orders of one Campaign (card #33) |
| `product_name` | text | no | `"Rose Attar"` | The AI cannot read the real name from a photo |
| `description` | text | no | `"12 ml, 450 taka, Eid offer"` | Her "Product description" box |
| `category` | text | **yes** | `"perfume"` | Comes from her shop |
| `occasion` | text | no, default `"regular"` | `"regular"` | No festival auto-pick yet (D73) |
| `place` | text | **yes** | `"reel"` | Where she will use it (D70) |
| `quality` | text | no | `"standard"` | Videos only |
| `length_seconds` | number | no | `10` | Videos only: 5, 8 or 10 (D67) |

### The credit fields ([app/models.py:67-68](../../app/models.py#L67-L68))

| Field | Meaning | Example (Standard video 10 s) |
|---|---|---|
| `total_credits` | The full price, shown once on the upload screen | `18` |
| `paid_credits` | Credits counted so far | `1` after Next, `3` after the preview, `18` after Generate |

`total_credits` never changes after the order is made. Only `paid_credits` goes up.

### How "required" and "optional" are written

```python
category: str                        # no default → required
description: str | None = None       # "| None" + "= None" → optional, empty at first
occasion: str = "regular"            # has a default → optional, starts as "regular"
```

In the database this shows as the column's "nullable" (can it be empty?):

| Column | Can be empty? |
|---|---|
| `category`, `place` | NO |
| `product_name`, `description`, `quality`, `length_seconds`, `campaign_id` | YES |

---

## 3. A trap I found: table classes do not check your input

A class with `table=True` does **not** check fields when you create it. Two surprises:

```python
order = Order(output_type="image", colour="red")
# 1. "colour" is not a field → it is quietly thrown away, no error
# 2. "category" is required but missing → still no error here
```

The error comes only later, when you **save**:

```
sqlalchemy.exc.IntegrityError: null value in column "category" violates not-null constraint
```

So: **check the customer's input before you make an `Order`**. The API routes (card #26) will do this with Pydantic shapes in `app/schemas.py`, which *do* check input at once.

I saw this while writing the tests. Before the new fields existed, `make_order()` passed `category=` and `place=` with no error at all.

---

## 4. Words you need

**Nullable**
A column that can be empty (`NULL` in the database, `None` in Python).
```python
length_seconds: int | None = None    # nullable: images have no length
```

**Not-null constraint**
A database rule: "this column must have a value". Saving without it fails.

**IntegrityError**
The error the database gives when a rule (like not-null) is broken.

**Dev database vs test database**
| Name | Used by | Emptied? |
|---|---|---|
| `ekattor` | the app, when you run it | never by tests |
| `ekattor_test` | pytest | before every test |

---

## 5. Try it yourself

```bash
# 1. Make an order and look at the defaults
.venv/bin/python -c "
from app.models import Order
o = Order(output_type='image', category='food', place='story')
print(o.occasion, o.description, o.total_credits)"
# regular None 0

# 2. See the table in PostgreSQL (after running the tests once)
/opt/homebrew/opt/postgresql@17/bin/psql -d ekattor_test -c '\d orders'

# 3. Run the tests
.venv/bin/pytest tests/test_models.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| New tests fail before the code | `.venv/bin/pytest tests/test_models.py -q` | `4 failed, 6 passed` (expected) |
| All tests pass after | `.venv/bin/pytest -v` | `20 passed` |
| The real table has the new columns | `psql -d ekattor_test` (column list) | all 25 columns, `category` and `place` not nullable |
| The dev database was safe to change | `psql -d ekattor` (count tables) | `0` tables, so nothing to drop |

---

## 7. Different from the plan

1. The plan said "drop and make the dev database again". The dev database `ekattor` had **no tables yet**, so I did not drop anything. The app makes the tables the first time it starts.
2. One extra test: `test_new_order_defaults`, to show every default in one place.
3. Your local `main` was 2 commits behind GitHub (PR #5, card #34). I updated it with `git pull --ff-only` before making this card's branch, `task-32/feature/order-upload-fields`.

---

## 8. What you learned

1. `str | None = None` makes a field optional; no default makes it required.
2. A table class does **not** check input when you create it. Check input first (Pydantic schemas, card #26), or the error only comes when you save.
3. Keep "the price she saw" (`total_credits`) separate from "what was taken" (`paid_credits`). Then the price can never change by accident.

## Next card

**#4 — File and VersionFile tables.** You will add 2 more tables: one row for every photo and result file.
