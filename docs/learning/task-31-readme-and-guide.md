# Task 31 — Update the README and the learning guide

Card: `kanban-md show 31` · Date: 12 Dec 2026 · Status: done

## In short

- **README.md** now says how to install, start and try the project in **fake mode ($0)**, how to switch to the real AI, and where to read more.
- **docs/LEARNING_GUIDE.md** is rewritten for the **new code**. The old guide described the deleted template version.
- I followed the README myself, step by step, in fake mode: the video order reached `done` and the video is 10.0 s.

---

## 1. What changed

| File | What changed | Lines |
|---|---|---|
| [README.md](../../README.md) | install, `./dev.sh`, try it in `/docs`, tests, real AI, links. **Read this first.** | 107 |
| [docs/LEARNING_GUIDE.md](../LEARNING_GUIDE.md) | rewritten: the customer steps, words, files, the flow, FastAPI and AI lessons, exercises, limits | 431 |

No code changed.

---

## 2. What is in the new learning guide

| Section | What it explains | Old version had |
|---|---|---|
| 1. Customer view | the 4 steps, the route for each, the credits | the old style templates |
| 2. Words | Celery, Redis, PostgreSQL, director, plan, engine, fingerprint... | thread, template, seed |
| 3. Files | every file in `app/`, with one line each | `jobs.py`, `reel_maker.py`... (deleted) |
| 4. Start | `./dev.sh`, fake or real, reading the logs | `run.sh` (gone) |
| 5. Big picture | API → Redis → worker, and why 2 worker lines | 1 thread |
| 6. One order | real order `54a42085`, 6 steps, with the function names | old job `48c556f8` |
| 7. Files to learn from | 13 files, their lines, the Python ideas in them | 10 old files |
| 8. FastAPI | path / form / JSON input, `Depends`, error codes, CORS | the same ideas, old code |
| 9. AI | ask for JSON, check it, never trust it fully, fakes, real cost | PyTorch inside the app (now in ComfyUI) |
| 10. Exercises | 11 small tasks in 3 weeks, all in fake mode | old tasks |
| 11. Limits | no login, files on this Mac, workers do not reload... | old limits |

**Line links:** the guide names functions (`create_order`, `run_step`) instead of line numbers. Line links go stale when later cards add code.

---

## 3. Words you need

**README**
The first file people see on GitHub. It must answer: what is this, and how do I start it?

**Fake mode**
All AI engines set to `fake`/`demo`. Every step works, the answers are fixed, and it costs $0.

**An environment variable wins over `.env`**
```bash
DIRECTOR_ENGINE=fake IMAGE_ENGINE=fake ./dev.sh   # fake, even if .env says openrouter
```

---

## 4. Try it yourself

Do what a new reader does: open [README.md](../../README.md), skip the install (you have it), and do "2. Start" and "3. Try it". About 2 minutes.

---

## 5. How I checked it works

| Check | How | Result |
|---|---|---|
| README "Try it" steps | the 6 steps with curl, in fake mode (`DIRECTOR_ENGINE=fake IMAGE_ENGINE=fake ./dev.sh`) | order `61139444`: `waiting_answers` → `waiting_preview_ok` → `done`; preview 200; video 10.0 s |
| No money spent | count `openrouter.ai` lines in the log | 0 |
| Install line | `brew list` | postgresql@17, redis, ffmpeg, fribidi are there |
| Guide facts | read the code for each function the guide names | 2 mistakes found and fixed (section 6) |
| Tests | `pytest -q`, exit code checked | `290 passed`, exit 0 |

**Not tested:** the install steps on a fresh Mac. I only checked that the tools are on this Mac.

---

## 6. Different from the plan

1. `python@3.12` is **not** in the brew line: on this Mac, uv brought its own Python 3.12.
2. While checking, I found 2 wrong sentences in my first draft of the guide and fixed them: scene pictures are **not** the preview picture, and there is no test for the name limit yet.
3. The old `storage/uploads/` and `storage/outputs/` folders are still on disk. The guide says they are safe to delete. I did not delete them.

---

## 7. What you learned

1. **Test the README** like a new reader: follow it word by word.
2. **Docs go stale** when code changes. Name functions, not line numbers.
3. A **learning guide** is best built around **one real example** (order `54a42085`), followed from start to end.

## Next card

**#33 — Campaign: several places from one upload.** It needs a product decision first (see the card).
