# Task 2 — Settings from the `.env` file

Card: `kanban-md show 2` · Date: 10 Dec 2026 · Status: done

## In short

- All settings now live in **one class**, `Settings`, in [app/config.py](../../app/config.py).
- You change a setting in a **`.env` file**, not in the code. Your OpenRouter key will go there too, and git never uploads it.
- The defaults cost **$0**: fake AI and the demo video engine.
- This is the first Python code of the new backend, and it has the first **5 tests**.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/config.py](../../app/config.py) | new | The `Settings` class. **Read this first.** | 83 |
| [app/\_\_init\_\_.py](../../app/__init__.py) | new, empty | Tells Python "`app` is a package" (a folder you can import from) | 0 |
| [.env.example](../../.env.example) | new | A copy of every setting with example values. You copy it to `.env`. | 37 |
| [tests/test_config.py](../../tests/test_config.py) | new | 5 tests for the settings | 45 |
| [tests/conftest.py](../../tests/conftest.py) | new | Safe setup that runs before every test | 25 |
| [tests/\_\_init\_\_.py](../../tests/__init__.py) | new, empty | Lets pytest find the `app` folder | 0 |

`.gitignore` already had `.env` in it, so I did not change it.

---

## 2. How to read `app/config.py`

Read it from top to bottom. It has 3 parts:

### Part 1 — Folder constants (lines 29–32)

```python
PROJECT_DIR = Path(__file__).resolve().parent.parent
```

| Piece | Meaning |
|---|---|
| `__file__` | The path of this file: `.../ekattor-studio/app/config.py` |
| `.resolve()` | Make it a full, clean path |
| `.parent` | Go up one folder → `.../ekattor-studio/app` |
| `.parent` again | Go up again → `.../ekattor-studio` |

So `PROJECT_DIR` is always the project folder, from wherever you start Python.

### Part 2 — The `Settings` class (lines 35–79)

Each line has the same shape:

```python
VIDEO_ENGINE: str = "demo"
#   name    : type  = default
```

`Settings` **inherits** from `BaseSettings` (from the pydantic-settings library). Inherit means: our class gets all the abilities of `BaseSettings` for free. The main ability: when you create `Settings()`, it looks for each name in 3 places, in this order:

| Order | Place | Example |
|---|---|---|
| 1 | Environment variable | `VIDEO_ENGINE=comfyui uvicorn ...` |
| 2 | The `.env` file | a line `VIDEO_ENGINE=comfyui` |
| 3 | The default in the class | `"demo"` |

The first place that has the name wins.

It also **converts the type**. A `.env` file only holds text, so `CREDIT_MARGIN=2.5` arrives as the text `"2.5"`. Because the class says `float`, you get the number `2.5`. If you write `CREDIT_MARGIN=abc`, Python stops with a clear error.

#### The rules line: `model_config` (lines 38–39)

```python
# Read the .env file in the project folder. Ignore unknown names in it.
model_config = SettingsConfigDict(env_file=PROJECT_DIR / ".env", extra="ignore")
```

`model_config` is a special name. pydantic-settings looks for it to find the class's rules. It is **not** a setting itself. This line sets 2 rules.

**Rule 1: `env_file=PROJECT_DIR / ".env"` — "read settings from this file"**

Without this rule, `Settings` would **not read any `.env` file**. It would use only environment variables and the defaults.

We give the **full path** (`/Users/.../ekattor-studio/.env`), not just `".env"`. A short `".env"` means "the `.env` in the folder where you started Python":

| You start Python from | `env_file=".env"` reads | `env_file=PROJECT_DIR / ".env"` reads |
|---|---|---|
| `ekattor-studio/` | `ekattor-studio/.env` ✅ | `ekattor-studio/.env` ✅ |
| `ekattor-studio/tests/` | `tests/.env` ❌ (does not exist) | `ekattor-studio/.env` ✅ |

So the full path always finds the right file.

**Rule 2: `extra="ignore"` — "skip names that are not in the class, do not crash"**

Example `.env`:

```
VIDEO_ENGINE=comfyui
MY_NOTE=hello          ← not in the Settings class
```

| Rule | What happens |
|---|---|
| `extra="ignore"` (ours) | `VIDEO_ENGINE` is used. `MY_NOTE` is skipped. Works fine. |
| `extra="forbid"` (the default) | Python stops with an error: `Extra inputs are not permitted` |

Why we want "ignore": later, other tools may share the same `.env` file (for example a line `CELERY_LOG_LEVEL=info`). Our app should not crash because of a line that belongs to something else.

> **Watch out:** a typo is also skipped quietly. If you write `VIDEO_ENGIN=comfyui` (missing "E"), there is no error, and the default `demo` is used. If a setting seems to have no effect, check the spelling first.

### Part 3 — One shared object (line 83)

```python
settings = Settings()
```

The settings are read **once**, when Python first imports this file. Every other file uses the same object:

```python
from app.config import settings
print(settings.VIDEO_ENGINE)      # demo
```

---

## 3. How to read the tests

### `tests/conftest.py` — runs before EVERY test

pytest reads `conftest.py` by itself. The function in it has `@pytest.fixture(autouse=True)`, so it runs before every test, without being asked. It does 2 safety jobs:

1. Moves storage and the database into a **new temp folder** (`tmp_path`). A test never touches your real files.
2. Forces the **fake** engines. Even if your `.env` says `openrouter`, a test never costs money.

`monkeypatch` changes a value **only during one test**, then puts it back.

### `tests/test_config.py` — 5 tests

| Test | What it proves |
|---|---|
| `test_defaults_are_fake_and_free` | With no `.env`, the engines are fake, and the video size works for the LTX model |
| `test_video_is_tall_9_by_16` | The video is tall (for Reels) |
| `test_environment_variable_wins` | An environment variable replaces the default, and `"2.5"` becomes the number `2.5` |
| `test_env_file_is_read` | Lines in a `.env` file are used, and a JSON list becomes a Python list |
| `test_tests_use_a_temporary_storage_folder` | `conftest.py` really moved storage into a temp folder |

Each test is a normal function whose name starts with `test_`. Inside, `assert something` means "this must be true, or the test fails".

---

## 4. Words you need

**Class**
A recipe for objects. `Settings` is the recipe. `settings = Settings()` makes one object from it.

**Type hint**
The `: str` or `: float` after a name. It tells Python and readers what kind of value goes there.
```python
DIRECTOR_CALLS: int = 4
```

**Inherit**
`class Settings(BaseSettings):` means `Settings` gets everything `BaseSettings` can do.

**Environment variable**
A name and value that your terminal gives to a program.
```bash
VIDEO_ENGINE=comfyui .venv/bin/python -c "from app.config import settings; print(settings.VIDEO_ENGINE)"
# comfyui
```

**`.env` file**
A text file with one `NAME=value` per line. Good for secrets, because git ignores it.

**Fixture**
A setup function for tests. pytest runs it before a test.

---

## 5. Try it yourself

```bash
# 1. See the default
.venv/bin/python -c "from app.config import settings; print(settings.VIDEO_ENGINE)"
# demo

# 2. Change it for one command
VIDEO_ENGINE=comfyui .venv/bin/python -c "from app.config import settings; print(settings.VIDEO_ENGINE)"
# comfyui

# 3. Make your own .env and change it there
cp .env.example .env
#    open .env, change CREDIT_MARGIN=3 to CREDIT_MARGIN=4, save
.venv/bin/python -c "from app.config import settings; print(settings.CREDIT_MARGIN)"
# 4.0

# 4. Run the tests
.venv/bin/pytest tests/test_config.py -v
```

You do **not** need a `.env` file yet. Without one, the defaults are used. If you made one in step 3, keep it. Git will not upload it.

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| The test fails before the code exists | `.venv/bin/pytest tests/test_config.py -v` | `ModuleNotFoundError: No module named 'app.config'` (expected) |
| All tests pass after | `.venv/bin/pytest -v` | `5 passed` |
| Settings load outside tests | `.venv/bin/python -c "from app.config import settings; ..."` | `demo 448 768 .../ekattor-studio/storage` |
| Git ignores `.env` but not `.env.example` | `git check-ignore -v .env .env.example` | only `.env` is ignored |

---

## 7. Different from the plan

1. **`DATABASE_URL`** uses a **full path** (`sqlite:////Users/.../storage/studio.db`), not `sqlite:///storage/studio.db`. With the short path, the database file would be made in whatever folder you start Python from.
2. I added **3 tests** more than the card asked for (`test_video_is_tall_9_by_16`, `test_environment_variable_wins`, `test_env_file_is_read`). They show how the settings work, which is useful for learning.

---

## 8. What you learned

1. A **class with type hints** can describe all your settings, and pydantic-settings fills it from the environment, the `.env` file, or the defaults.
2. **Secrets go in `.env`**, which git ignores. `.env.example` shows others what to fill in.
3. **Tests are plain functions** with `assert`. A `conftest.py` fixture makes every test safe and free.

## Next card

**#3 — Order table in SQLite.** You will turn a Python class into a database table, and save and load an order.
