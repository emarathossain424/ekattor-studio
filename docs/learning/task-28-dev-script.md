# Task 28 — Start script and a fake run by hand

Card: `kanban-md show 28` · Date: 12 Dec 2026 · Status: done

## In short

- **`./dev.sh` starts every program in one terminal**: it checks PostgreSQL, starts Redis, the 2 Celery workers and the API. **Ctrl+C stops them all.**
- Each log line starts with the program's name (`[ai]`, `[video]`, `[api]`), so you can see who wrote it.
- I ran **one whole fake video order by hand** on the real server (order `816a847d`). It reached `done`, and the 10-second video plays.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [dev.sh](../../dev.sh) | new | the start script. **Read this first.** | 74 |
| this note | new | — | — |

No Python code changed. The tests did not change.

---

## 2. The flow, step by step

### What `./dev.sh` does

```
./dev.sh
  │ 1. pg_isready            PostgreSQL running?   no → print how to start it, stop
  │ 2. redis-cli ping        Redis running?        no → start redis-server
  │ 3. celery ... -Q ai      worker "ai"     (4 jobs at once)   ──┐
  │ 4. celery ... -Q video   worker "video"  (1 job at a time)  ──┤ all write to this terminal,
  │ 5. uvicorn ... --reload  the API on port 8000               ──┘ each line with [name] in front
  │ 6. wait                  sleep until Ctrl+C
  ▼
Ctrl+C → trap runs "kill 0" → every program the script started stops
```

| Step | Part of [dev.sh](../../dev.sh) | Why |
|---|---|---|
| `export DYLD_FALLBACK_LIBRARY_PATH=...` | top | Bangla text needs it (card #13) |
| PostgreSQL check | section "1. PostgreSQL" | it is a brew service, so we only check it |
| Redis | section "2. Redis" | start it only if it is not running yet |
| `trap '...; kill 0' EXIT` | "Stop everything on Ctrl+C" | one Ctrl+C stops all |
| `add_name` | small function | puts `[ai] ` in front of each line |
| workers + API | sections 3, 4, 5 | the `&` at the end runs each one in the background |

### The fake order I ran by hand (order `816a847d`)

All engines were `fake` / `demo` (the defaults; there is no `.env` file). **$0 spent.**

| # | What I did (in `/docs` or with curl) | Status after | Credits paid |
|---|---|---|---|
| 1 | `POST /api/orders`: video, `meta_ad`, Standard, 10 s, `static/sample-attar.png`, "Rose Attar" | `asking` → `waiting_answers` (6 questions, in ~1 s) | 1 of 18 |
| 2 | `POST /orders/816a847d/photos`: the label photo for question `q6` | `waiting_answers` | 1 |
| 3 | `POST /orders/816a847d/answers`: Roses, Calm and rich, label + cap, old price yes, "Eid sale" | `making_preview` → `waiting_preview_ok` | 3 |
| 4 | looked at the preview: 2 upgraded photos + `preview_1.png` (both open at `/files/...`) | — | 3 |
| 5 | `POST /orders/816a847d/preview` `{"ok": true, "use_original": [3]}` ("Generate") | `making_result` → `done` | **18 = total** |
| 6 | opened `/files/orders/816a847d/result_v1.mp4` | — | — |

The video: **10.0 s, H.264 picture + AAC sound, 448×768 (tall)**. A frame at 5 s shows the bottle with "Rose Attar" on it.

---

## 3. The main part explained

| Shell piece | What it does | Example in dev.sh |
|---|---|---|
| `&` at the end | run in the background, go to the next line at once | `uvicorn ... &` |
| `\|` (pipe) | send one program's output into another | `celery ... \| add_name ai` |
| `2>&1` | send error output to the same place as normal output | `celery ... 2>&1 \| add_name ai` |
| `trap 'cmd' EXIT` | run `cmd` when the script ends | `trap '...; kill 0' EXIT` |
| `kill 0` | stop every program in this script's group | — |
| `wait` | sleep until the background programs end | last line |
| `set -e` / `set +e` | stop at the first error / do not stop | on for the checks, off after |

**Why the two workers have names** (`-n ai@%h`, `-n video@%h`): two Celery workers on one Mac must have different names, or Celery prints a warning. `%h` is the computer's name.

**Why Redis started by someone else is safe:** `kill 0` only stops programs that dev.sh started. If Redis was already running, dev.sh did not start it, so it keeps running. I tested this.

---

## 4. Words you need

**Process**
One running program. `./dev.sh` starts 5 processes (Redis, 2 workers, the API, plus itself).

**Background (`&`)**
The program runs, but the script does not wait for it.
```bash
sleep 100 &      # the next line runs at once
```

**Signal**
A short message the system sends to a program. Ctrl+C sends `INT` ("stop, please"). `kill` sends `TERM` by default.

**Process group**
All programs started by one script. `kill 0` sends the signal to the whole group.

---

## 5. Try it yourself

```bash
./dev.sh
# wait for:  [dev] Started. Open http://127.0.0.1:8000/docs
```

Then, in a second terminal:

```bash
curl -s http://127.0.0.1:8000/api/health
# {"redis":true,"comfyui":false,"openrouter_key":false}
```

Then in http://127.0.0.1:8000/docs, do the 6 steps in the table in section 2. Watch the first terminal: you see `[ai] Task app.worker.preview_task[...] succeeded` when a job ends. Press **Ctrl+C** to stop everything.

---

## 6. How I checked it works

| Check | How | Result |
|---|---|---|
| All programs start | `./dev.sh`, then `/api/health` | `redis: true`; both workers say `ready` |
| Fake video order | the 6 steps in section 2 | `done`, 18 of 18 credits paid |
| Preview files open | `curl /files/orders/816a847d/preview_1.png` | 200, `image/png` |
| The video plays | `ffprobe result_v1.mp4` + a frame at 5 s | 10 s, picture + sound, the bottle with its name |
| Ctrl+C stops all | Ctrl+C sent in a fake terminal (Python `pty`) | 4 programs → 0 left |
| Redis started before is kept | start Redis first, then dev.sh, then Ctrl+C | Redis still answers `PONG` |
| All tests | `pytest -q`, exit code checked | `271 passed`, exit 0 |

**Not tested:**
- I did not open the video in a browser player. I checked it with `ffprobe` and one frame.
- I did not test what happens when PostgreSQL is stopped (the script should print how to start it).
- A **real** run with OpenRouter (costs money). That is card #30.
- ComfyUI / Pro video. ComfyUI is started by hand.

---

## 7. Different from the plan

1. **The `video` worker shows all 3 jobs in its list** (`[tasks]`). That is normal: every worker knows every job, but it only takes jobs from its own line (`-Q video`).
2. **Ctrl+C did not work when I started dev.sh as a background job** in my tool. Bash ignores Ctrl+C for background jobs. In a normal terminal it works; I tested that with a fake terminal.
3. **The plan's other steps** (remove old code, README, real run) are cards #29, #30 and #31.

---

## 8. What you learned

1. **One script can start many programs** with `&`, and stop them all with `trap ... kill 0`.
2. **Names in front of log lines** make mixed logs from many programs easy to read.
3. **A run by hand on the real server** checks what tests cannot: Redis, real workers and real files working together.

## Next card

**#29 — Remove the old template code.**
