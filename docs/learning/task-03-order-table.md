# Task 3 — Order table in PostgreSQL

Card: `kanban-md show 3` · Date: 10 Dec 2026 · Status: done

> **Changed on 10 Dec 2026:** this task was first built with SQLite. You then decided to use **PostgreSQL**, because user data will need it later. This note describes the PostgreSQL version.

## In short

- An order can now be **saved** in the database and **loaded back** later.
- The `Order` class in [app/models.py](../../app/models.py) is both a normal Python class **and** a database table.
- [app/db.py](../../app/db.py) connects to the database. It has 4 small functions.
- **PostgreSQL 17** runs in the background on your Mac. There are 2 databases: `ekattor` (yours) and `ekattor_test` (only for tests).
- 6 new tests. All 11 tests pass.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/models.py](../../app/models.py) | new | The `Order` table. **Read this first.** | 70 |
| [app/db.py](../../app/db.py) | new | Connects to the database | 50 |
| [tests/test_models.py](../../tests/test_models.py) | new | 6 tests | 90 |
| [tests/conftest.py](../../tests/conftest.py) | changed | Now uses the test database and empties it before each test | 36 |
| [app/config.py](../../app/config.py) | changed | New settings `DATABASE_URL` and `TEST_DATABASE_URL` | — |
| [requirements.txt](../../requirements.txt) | changed | Added `psycopg[binary]` | — |
| [.env.example](../../.env.example) | changed | Added the 2 database addresses | — |

---

## 2. PostgreSQL on your Mac

**PostgreSQL** (often called "Postgres") is a **database server**: a program that runs all the time in the background and keeps the data.

| What | Detail |
|---|---|
| Installed with | `brew install postgresql@17` (version 17.12) |
| Started with | `brew services start postgresql@17` — it also starts by itself when you log in |
| Address | `localhost`, port `5432` |
| Your database | `ekattor` |
| Test database | `ekattor_test` — tests **delete everything** in it before each test |

**psycopg** is the Python library that talks to Postgres. SQLModel uses it for us; we never call it directly.

### The database address

```
postgresql+psycopg://localhost/ekattor
└────┬───┘ └──┬──┘   └───┬───┘ └──┬──┘
 database   Python     where     database
   type     driver               name
```

On a real server you also need a user and password: `postgresql+psycopg://USER:PASSWORD@HOST:5432/ekattor`. On your Mac, Homebrew made your Mac user a Postgres user, so no password is needed.

### The `psql` tool

`psql` is a terminal program to look inside Postgres. Homebrew did not add it to your PATH (the list of folders your terminal looks in), so use the full path:

```bash
/opt/homebrew/opt/postgresql@17/bin/psql -d ekattor
```

> Tip: to type just `psql`, add this line to `~/.zshrc`, then open a new terminal:
> `export PATH="/opt/homebrew/opt/postgresql@17/bin:$PATH"`
> I did **not** change your `~/.zshrc`.

---

## 3. The big idea: a class that is also a table

A database **table** is like a spreadsheet. Each **column** is one field. Each **row** is one order.

```
Table "orders"
┌──────────┬─────────────┬─────────┬────────┬───────┬───────────────────────┐
│ id       │ output_type │ quality │ status │ busy  │ answers               │
├──────────┼─────────────┼─────────┼────────┼───────┼───────────────────────┤
│ a1b2c3d4 │ video_ad    │ standard│ asking │ false │ {}                    │
│ 9f8e7d6c │ image       │         │ done   │ false │ {"q1": "Eid promo"}   │
└──────────┴─────────────┴─────────┴────────┴───────┴───────────────────────┘
```

**SQLModel** turns a Python class into that table:

```python
class Order(SQLModel, table=True):   # table=True  →  "make a table for this class"
    __tablename__ = "orders"
    id: str = Field(default_factory=new_id, primary_key=True)
    output_type: str
    status: str = "asking"
```

| Python | Database |
|---|---|
| the class `Order` | the table `orders` |
| a field like `status: str` | a column `status` (text) |
| one object `Order(...)` | one row |

---

## 4. How to read `app/models.py`

Read it from top to bottom.

### Two helper functions (lines 20–27)

| Function | Returns | Example |
|---|---|---|
| `new_id()` | 8 random letters and numbers | `"a1b2c3d4"` |
| `now()` | the time now, in UTC | `2026-12-10 08:15:00+00:00` |

UTC is one clock for the whole world, so times never mix up between countries.

### The `Order` class (lines 30–70)

`__tablename__ = "orders"` (line 33) sets the table's name. Without it, the name would be `order`, which is also an SQL keyword. That makes hand-written SQL harder.

The fields are in 5 groups, with a comment line on each group. Three kinds of field:

| Kind | Example | Meaning |
|---|---|---|
| **Required** (no `=`) | `output_type: str` | You must give it: `Order(output_type="image", ...)` |
| **With a default** | `status: str = "asking"` | If you do not give it, it is `"asking"` |
| **Can be empty** | `error: str \| None = None` | Either text or `None` (nothing) |

Two special `Field(...)` settings:

| Setting | Used on | Why |
|---|---|---|
| `primary_key=True` | `id` | The id is the unique "name" of each row. No two orders can have the same id. |
| `default_factory=new_id` | `id`, `created_at`, lists, dicts | Call the function **for each new order**, so every order gets its **own** new value |

> **Why `default_factory=list`, not `= []`?**
> With `= []`, all orders would share **one** list. Adding a question to one order would add it to all of them. `default_factory=list` makes a new empty list for each order.

### JSONB columns (lines 53–55)

```python
questions: list = Field(default_factory=list, sa_column=Column(JSONB))
```

A normal column holds one value (text, number). A **JSONB** column holds a whole list or dict. We use it for `questions`, `answers` and `plan`, because their shape comes from the director and can change. JSONB is PostgreSQL's JSON type. Postgres can even search inside it (useful later).

### The method `set_progress` (lines 66–70)

```python
order.set_progress("Making your image", 40)
```

It changes 3 fields at once: `step_text`, `progress`, `updated_at`. Card #23 (Celery) uses it to move the progress bar.

---

## 5. How to read `app/db.py`

| Function | Line | What it does | Who uses it |
|---|---|---|---|
| `get_engine()` | 23 | Makes the **engine** the first time, then gives back the same one | the other 3 functions |
| `create_tables()` | 36 | Makes every table that does not exist yet | the API at start (card #25), tests |
| `new_session()` | 42 | Opens a **session**, for scripts and Celery workers | card #23 |
| `get_session()` | 47 | The same, for FastAPI routes | card #25 |

As a user of this file, you only need **2 of them**: `create_tables()` once, then `new_session()` each time you save or load.

### Why `get_engine()` waits until it is needed

The engine is made the first time `get_engine()` is called, **not** when Python reads the file. Why: `conftest.py` switches `DATABASE_URL` to the test database **before each test**. If the engine were made at import time, it would already point to your real database.

`_engines = {}` (line 20) remembers one engine for each database address.

### How `models.py` and `db.py` connect

```
models.py:  class Order(SQLModel, table=True)  ──adds itself to──▶  SQLModel.metadata (list of tables)
db.py:      create_tables()  ──reads that list──▶  makes every missing table in Postgres
```

That is why `create_tables()` first runs `import app.models`: if Python never reads `models.py`, the list is empty, and no table is made.

---

## 6. How the tests stay safe

[tests/conftest.py](../../tests/conftest.py) runs before **every** test:

1. **Safety check:** stops if `TEST_DATABASE_URL` does not end in `_test`. So a mistake can never empty your real database.
2. Switches `DATABASE_URL` to `ekattor_test`.
3. **Drops** (deletes) all tables, then makes them again. Each test starts with empty tables.

I checked after the tests: your real `ekattor` database still has **0 tables**.

---

## 7. Words you need

**Database server**
A program that keeps data and answers requests from other programs. PostgreSQL is one.

**Engine**
The object that knows **where** the database is and **how** to connect.

**Session**
One "conversation" with the database. You add or change objects, then `commit()` saves them all.
```python
with new_session() as session:     # open
    session.add(order)              # "please save this"
    session.commit()                # really save it now
                                    # the "with" block closes the session
```

**Commit**
"Save all my changes now." Before `commit()`, nothing is saved.

**Primary key**
The column that makes each row unique. Here: `id`.

**Driver**
A library that lets a programming language talk to one kind of database. Here: psycopg.

---

## 8. ⚠️ Three traps to remember

### Trap 1: change JSON fields by giving a NEW value

```python
order.answers["q1"] = "Eid promo"                       # ❌ NOT saved
order.answers = {**order.answers, "q1": "Eid promo"}    # ✅ saved (a NEW dict)
```

SQLModel only notices when you **give the field a new value**. Changing something **inside** the dict does not tell it anything. `{**order.answers, "q1": ...}` means "copy the old answers into a new dict, and set q1". The test `test_json_field_must_be_replaced_not_changed_in_place` shows both cases.

### Trap 2: read what you need BEFORE the session closes

```python
with new_session() as session:
    session.add(order)
    session.commit()
print(order.status)        # ❌ DetachedInstanceError
```

`commit()` marks the object's values as old, so they are loaded again the next time you read them. But the session is already closed, so there is no connection to load from. **Fix:** read inside the `with` block:

```python
with new_session() as session:
    session.add(order)
    session.commit()
    order_id = order.id    # ✅ read it here
```

[tests/test_models.py:45](../../tests/test_models.py#L45) does exactly this.

### Trap 3: `create_tables()` never changes an existing table

It only makes **missing** tables. If you add a new field to `Order` later, the old `orders` table does **not** get the new column, and your code fails with "column does not exist".

| Situation | What to do |
|---|---|
| Now (test data only) | Delete and make the database again: `dropdb ekattor && createdb ekattor` (full path: `/opt/homebrew/opt/postgresql@17/bin/`) |
| Later (real customer data) | Use a **migration** tool, for example **Alembic**. A migration is a small script that changes a table without losing data. |

I tested traps 2 and 3 for real before writing this.

---

## 9. Try it yourself

```bash
# Save one order in YOUR database
.venv/bin/python -c "
from app.db import create_tables, new_session
from app.models import Order
create_tables()
with new_session() as session:
    order = Order(output_type='image', description='A gold perfume bottle')
    session.add(order)
    session.commit()
    print('saved', order.id, order.status)
"

# Look inside the database
/opt/homebrew/opt/postgresql@17/bin/psql -d ekattor -c "SELECT id, output_type, status FROM orders;"

# Run the tests
.venv/bin/pytest tests/test_models.py -v
```

---

## 10. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code exists | `.venv/bin/pytest tests/test_models.py -v` | error: no module `app.db` (expected) |
| All tests pass on Postgres | `.venv/bin/pytest -v` | `11 passed` |
| JSON columns are really JSONB | `psql -d ekattor_test` → column types of `orders` | `questions`, `answers`, `plan`: `jsonb` |
| Tests did not touch your database | count tables in `ekattor` | `0` |
| Traps 2 and 3 are real | small scripts | `DetachedInstanceError`; new column **not** added |

---

## 11. Different from the plan

1. **PostgreSQL instead of SQLite** (your decision on 10 Dec 2026). This removed 3 SQLite-only parts from `db.py`: WAL mode, `check_same_thread`, and making the `storage/` folder. `db.py` went from 60 to 50 lines.
2. The plan said `app.db.engine` (a variable). I made it a function, **`get_engine()`**, so tests can switch to the test database first.
3. The table is called **`orders`**, as the design says.
4. I added **4 tests** more than the card asked for: default values, `set_progress`, the test database, and the JSON trap.

---

## 12. What you learned

1. **SQLModel** turns a class into a table: the class is the table, fields are columns, objects are rows.
2. To save: open a **session**, `add()`, then `commit()`. Read values **before** the session closes.
3. **Tests use their own database**, which is emptied before every test, so your real data is always safe.

## Next card

**#4 — File and VersionFile tables.** Two more tables: one row for every photo and result file, and a link table between files and versions.
