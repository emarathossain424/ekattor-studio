"""
worker.py — the background worker (Celery), and run_step: the safe wrapper for every job.

WHY A WORKER
Making questions, previews and videos is slow (seconds to minutes). The API must
answer at once (card #25), so it does not do this work itself. It puts a job in a
waiting line, and a separate program, the WORKER, takes jobs from the line and
does them.

    API ──"make the preview for a1b2c3d4"──▶ Redis (the waiting line) ──▶ worker

Celery is the Python library for this. Redis holds the waiting lines ("queues").
Two lines (card #24): "ai" (4 jobs at once) and "video" (1 at a time, Pro video).

Start a worker (card #28 starts them for you):
    celery -A app.worker worker -Q ai --concurrency 4

RUN_STEP: EVERY JOB GOES THROUGH IT
    run_step(order_id, work, "Making your preview")

It sets busy, runs `work`, saves the next status, turns any error into simple
words for her, and ALWAYS clears busy at the end, even after a crash.
Card #24 adds the jobs themselves (ask questions, preview, result).
"""
import logging

from celery import Celery

from app.config import settings
from app.db import new_session
from app.models import Order
from app.services.director import DirectorError
from app.services.openrouter import OpenRouterError
from app.services.text_drawer import TextDrawError
from app.services.video_engines.base import VideoError

log = logging.getLogger(__name__)

# The message she sees when something we did not expect goes wrong (a bug).
UNKNOWN_ERROR = "Something went wrong. Please try again."

# Our own errors already have a simple message for her. We show it as it is.
SIMPLE_ERRORS = (DirectorError, VideoError, TextDrawError)


# --- The Celery app ------------------------------------------------------------------

celery_app = Celery("studio", broker=settings.REDIS_URL)
celery_app.conf.task_default_queue = "ai"        # jobs go to the "ai" line unless we say otherwise
celery_app.conf.task_acks_late = True            # a job counts as done only when it FINISHES,
                                                 # so if the worker crashes, the job goes back in line
celery_app.conf.worker_prefetch_multiplier = 1   # a worker takes one job at a time, not a pile


# --- run_step ---------------------------------------------------------------------------

def run_step(order_id, work, step_text):
    """Run one job for an order, safely.

    order_id   which order
    work       a function work(session, order) that does the job and returns the next status
    step_text  what she sees while it runs, for example "Making your preview"
    """
    with new_session() as session:
        order = session.get(Order, order_id)
        if order is None:
            log.warning("run_step: order %s not found", order_id)
            return

        # 1. Busy: the API now refuses a second click (card #5), and she sees what is happening.
        order.busy = True
        order.error = None
        order.set_progress(step_text, 0)
        session.add(order)
        session.commit()

        try:
            # 2. Do the job. It returns the next status, for example "waiting_answers".
            next_status = work(session, order)
            order.status = next_status

        except OpenRouterError as error:
            # A network or server problem. Save the message, then raise it again,
            # so Celery can wait and try again (card #24).
            forget_unsaved_changes(session, order)
            order.error = str(error)
            raise

        except SIMPLE_ERRORS as error:
            # One of our own errors: it already has a simple message for her.
            forget_unsaved_changes(session, order)
            order.error = str(error)

        except Exception:
            # Anything else is a bug. She gets a simple message; the full details go to the log.
            forget_unsaved_changes(session, order)
            order.error = UNKNOWN_ERROR
            log.exception("run_step: the job for order %s crashed", order_id)

        finally:
            # 3. ALWAYS, worked or failed: not busy any more, and save.
            order.busy = False
            session.add(order)
            session.commit()


def forget_unsaved_changes(session, order):
    """Throw away the changes the failed job did NOT save yet, and read the order again.

    Without this, a job that changed the order and then crashed would leave it half
    changed. Files and rows the job already saved (committed) stay, so "Try again"
    can reuse them (card #22).
    """
    session.rollback()
    session.refresh(order)
