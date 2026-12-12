# Task 1 — Install new libraries and Redis

Card: `kanban-md show 1` · Date: 9 Dec 2026 · Status: done

## In short

- I listed the Python libraries the new backend needs in [requirements.txt](../../requirements.txt) and installed them.
- I installed **Redis** on the Mac with Homebrew.
- No Python code was written in this task. This task gets the tools ready.

---

## 1. What changed

| File | Change |
|---|---|
| [requirements.txt](../../requirements.txt) | New list of libraries, one comment on each line |

That is the only file. Read it now. It is 25 lines long.

---

## 2. The libraries, and why each one is needed

| Library | Version | What it does | First used in card |
|---|---|---|---|
| `fastapi` | 0.166.0 | Builds the web API (the routes React calls) | #25 |
| `uvicorn` | — | The program that runs the FastAPI app | #25 |
| `python-multipart` | — | Lets FastAPI read uploaded photos | #26 |
| `pydantic-settings` | 2.16.4 | Reads settings from the `.env` file | #2 |
| `sqlmodel` | 0.0.50 | Python classes that are also database tables | #3 |
| `celery[redis]` | 5.7.0 | Runs slow work in the background. `[redis]` also installs the `redis` library, so Celery can talk to Redis | #23 |
| `httpx` | 0.29.0 | Sends web requests to OpenRouter and ComfyUI | #6 |
| `pillow` | 13.0.0 | Opens, draws on and saves images | #12 |
| `pytest` | 9.2.0 | Runs our tests | #2 |

**I removed** `torch`, `diffusers`, `transformers` and 5 other AI libraries from the list. The new plan makes AI video with **ComfyUI**, and ComfyUI has its own copy of these libraries. They are still installed in `.venv`, so nothing breaks. They are just not on the list anymore.

---

## 3. Two words you need

### Virtual environment (`.venv`)

A folder with this project's **own** Python and libraries. Other projects on your Mac cannot change it.

```
.venv/bin/python      ← the Python for THIS project
.venv/lib/.../site-packages/   ← the libraries are saved here
```

Always run Python from it: `.venv/bin/python`, `.venv/bin/pytest`.

### uv

A fast tool that installs Python libraries. This project's `.venv` was made with uv, so it has **no `pip`** inside. Use this command to install:

```bash
uv pip install -r requirements.txt --python .venv/bin/python
```

- `-r requirements.txt` = "install everything on this list"
- `--python .venv/bin/python` = "install into this project's environment"

> The build plan said `.venv/bin/pip install ...`. That does not work here. The command above is the right one.

---

## 4. Redis

**Redis** is a small, very fast database that keeps data in memory. In this project it holds the **waiting lines** (queues) for background work:

```
FastAPI ── "please make this image" ──▶ Redis (waiting line) ──▶ Celery worker takes it
```

Redis is a separate **program**, not a Python library. So it is installed with Homebrew, not with uv.

Installed version: **8.12.2**.

### Try it yourself (1 minute)

```bash
redis-server                 # Terminal 1: start Redis. Leave it running.
redis-cli ping               # Terminal 2: should print PONG
redis-cli set hello world    # save a value
redis-cli get hello          # prints "world"
```

Press `Ctrl + C` in Terminal 1 to stop Redis.

You can also start it in the background, so it runs all the time: `brew services start redis`. I did **not** do this. Card #28 starts Redis with the other programs.

---

## 5. How I checked it works

| Check | Command | Result |
|---|---|---|
| All libraries load | `.venv/bin/python -c "import sqlmodel, celery, httpx, pydantic_settings, pytest, fastapi, PIL"` | no error |
| Redis is installed | `redis-server --version` | `v=8.12.2` |
| Redis answers | start Redis on a test port, then `redis-cli -p 6390 ping` | `PONG` |

Run the first two commands yourself. If you see no red error text, it works.

---

## 6. What you learned

1. `requirements.txt` is a shopping list of libraries. Anyone can install the same list with one command.
2. Each project has its own `.venv`, so projects do not break each other.
3. Some tools are **Python libraries** (installed with uv). Others are **programs** (installed with Homebrew). Redis is a program. The `redis` library is the Python part that talks to it.

## Next card

**#2 — Settings from the `.env` file.** You will write the first Python code: a `Settings` class, and the first test.
