#!/bin/bash
# dev.sh — start every program the app needs, in ONE terminal.
#
# How to use:
#     ./dev.sh            start everything
#     Ctrl+C              stop everything
#
# What it starts (card #28):
#     1. checks PostgreSQL     (the database; it runs as a brew service, so we only check it)
#     2. Redis                 (the waiting line for jobs), if it is not running yet
#     3. Celery worker "ai"    (questions, previews, images, Standard video), 4 jobs at once
#     4. Celery worker "video" (Pro video with ComfyUI), 1 job at a time
#     5. the API (uvicorn)     http://127.0.0.1:8000/docs
#
# ComfyUI is NOT started here. Start it by hand, only for Pro video (card #19).
#
# Each line in the terminal starts with the program's name, for example
#     [ai]    Task app.worker.ask_questions_task[...] succeeded
# so you can see which program wrote it.

# Stop at the first error in this setup part.
set -e

# Go to the project folder (the folder this file is in), so the paths below work.
cd "$(dirname "$0")"

# The Mac needs this, or Bangla text on photos stops with TextDrawError (card #13).
export DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib

# --- 1. PostgreSQL ----------------------------------------------------------------------
if ! pg_isready -q; then
    echo "PostgreSQL is not running. Start it with:  brew services start postgresql@17"
    exit 1
fi
echo "[dev] PostgreSQL is running."

# --- 2. Redis ---------------------------------------------------------------------------
if redis-cli ping > /dev/null 2>&1; then
    echo "[dev] Redis is already running."
    STARTED_REDIS=no
else
    echo "[dev] Starting Redis..."
    redis-server --save "" --appendonly no > /dev/null &
    STARTED_REDIS=yes
fi

# From here on, a program may stop by itself. That must not stop this script.
set +e

# --- Stop everything on Ctrl+C ------------------------------------------------------------
# "trap ... EXIT" runs the command when this script ends (Ctrl+C or an error).
# "kill 0" stops every program this script started.
# If Redis was running before us, it is not ours, so kill 0 does not touch it.
trap 'echo; echo "[dev] Stopping everything..."; kill 0' EXIT

# add_name NAME: puts "[NAME] " in front of every line a program writes.
add_name() {
    while IFS= read -r line; do
        echo "[$1] $line"
    done
}

# --- 3 and 4. The two Celery workers --------------------------------------------------------
# "2>&1" sends the error output to the same place, so we see it with the name in front.
.venv/bin/celery -A app.worker worker -Q ai --concurrency 4 -n ai@%h --loglevel info 2>&1 | add_name ai &
.venv/bin/celery -A app.worker worker -Q video --concurrency 1 -n video@%h --loglevel info 2>&1 | add_name video &

# --- 5. The API --------------------------------------------------------------------------
.venv/bin/uvicorn app.main:app --reload --port 8000 2>&1 | add_name api &

echo "[dev] Started. Open http://127.0.0.1:8000/docs   (Ctrl+C stops everything)"

# Wait here until Ctrl+C.
wait
