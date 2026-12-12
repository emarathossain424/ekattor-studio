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

THE 3 JOBS (card #24). Each takes only the order id.
    ask_questions_task   asking          → waiting_answers      (the director's questions)
    preview_task         making_preview  → waiting_preview_ok   (video preview, card #20)
    make_result_task     making_result   → done                 (the image or video, #21, #22)

The API sends a job with send(session, job, order), and "Try again" with retry(session, order).
Her typed change (preview change or edit) waits on the order in order.pending_changes.
"""
import logging

from celery import Celery
from kombu.exceptions import OperationalError

from app import order_flow
from app.config import settings
from app.db import new_session
from app.models import Order
from app.services import director, files, result_maker
from app.services.director import DirectorError
from app.services.director_shapes import Plan
from app.services.openrouter import OpenRouterError
from app.services.text_drawer import TextDrawError
from app.services.video_engines.base import VideoError

log = logging.getLogger(__name__)

# The message she sees when something we did not expect goes wrong (a bug).
UNKNOWN_ERROR = "Something went wrong. Please try again."

# Our own errors already have a simple message for her. We show it as it is.
SIMPLE_ERRORS = (DirectorError, VideoError, TextDrawError)

# What she sees if the job cannot even be put in the waiting line (Redis is not running).
WORKER_NOT_RUNNING = "We could not start your job right now. Please try again in a minute."

# No internet or a server error (OpenRouterError): try again this many more times,
# waiting this many seconds first.
NETWORK_RETRIES = 2
RETRY_WAIT_SECONDS = 10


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


# --- The work of each job --------------------------------------------------------------
# Each one does the job for an order that run_step has loaded, and returns the next status.

def ask_questions_work(session, order):
    """The director looks at her photos and writes 5 or 6 questions."""
    photos = files.photos_for(session, order.id)
    questions, cost = director.ask_questions(order, photos)

    question_dicts = []
    for question in questions:
        question_dicts.append(question.model_dump())       # a Question → a plain dict, to save as JSON
    order.questions = question_dicts
    order.real_cost_usd = order.real_cost_usd + cost
    return order_flow.WAITING_ANSWERS


def preview_work(session, order):
    """The video preview, with her change if she typed one."""
    result_maker.make_preview(session, order, order.pending_changes)
    order.pending_changes = None                            # done
    return order_flow.WAITING_PREVIEW_OK


def result_work(session, order):
    """The final image or video.

    Image, first time: the director writes the plan now (images have no plan screen, D46).
    An edit: the director changes the plan with her change first.
    """
    photos = files.photos_for(session, order.id)
    if order.plan is None:
        plan, cost = director.write_plan(order, photos)
        order.plan = plan.model_dump()
        order.real_cost_usd = order.real_cost_usd + cost
    elif order.pending_changes:
        old_plan = Plan.model_validate(order.plan)
        plan, cost = director.apply_changes(order, old_plan, order.pending_changes, photos)
        order.plan = plan.model_dump()
        order.real_cost_usd = order.real_cost_usd + cost

    result_maker.make_result(session, order)
    order.pending_changes = None                            # done
    return order_flow.DONE


# --- The 3 Celery jobs ------------------------------------------------------------------
# "@celery_app.task" turns a normal function into a job that a worker can run.
# bind=True gives the job a first parameter, `job` (the running job itself),
# so it can ask Celery to try again: job.retry(...).

@celery_app.task(bind=True, max_retries=NETWORK_RETRIES)
def ask_questions_task(job, order_id):
    run_with_network_retry(job, order_id, ask_questions_work, "Preparing your questions")


@celery_app.task(bind=True, max_retries=NETWORK_RETRIES)
def preview_task(job, order_id):
    run_with_network_retry(job, order_id, preview_work, "Making your preview")


@celery_app.task(bind=True, max_retries=NETWORK_RETRIES)
def make_result_task(job, order_id):
    run_with_network_retry(job, order_id, result_work, "Making your result")


def run_with_network_retry(job, order_id, work, step_text):
    """run_step, and if the network failed (OpenRouterError), ask Celery to try again later.

    After NETWORK_RETRIES more tries, Celery gives up. The order then keeps the error
    message (from run_step), is not busy, and she can press "Try again" herself.
    """
    try:
        run_step(order_id, work, step_text)
    except OpenRouterError as error:
        raise job.retry(exc=error, countdown=RETRY_WAIT_SECONDS)


# --- Sending jobs, and "Try again" ------------------------------------------------------

class WorkerNotRunning(Exception):
    """The job could not be put in the waiting line (Redis is not running). Simple message inside."""


# Which job to run again for each working status.
JOB_FOR_STATUS = {
    order_flow.ASKING: ask_questions_task,
    order_flow.MAKING_PREVIEW: preview_task,
    order_flow.MAKING_RESULT: make_result_task,
}


def send(session, job, order):
    """Put a job for this order in the right waiting line.

    The order is marked busy FIRST, so a fast double click is refused at once (card #5).
    Only a Pro video RESULT goes to the "video" line (one at a time, it uses the Mac's GPU).
    Everything else, even a Pro PREVIEW (a picture), goes to the "ai" line.
    """
    order.busy = True
    session.add(order)
    session.commit()

    queue = "ai"
    if job is make_result_task and order.quality == "pro":
        queue = "video"

    try:
        job.apply_async(args=[order.id], queue=queue)
    except OperationalError:
        # Redis is not running, so no job is in the line. Without this, the order would
        # stay busy forever with nothing working on it.
        order.busy = False
        order.error = WORKER_NOT_RUNNING
        session.add(order)
        session.commit()
        log.error("send: could not put the job for order %s in the line (is Redis running?)", order.id)
        raise WorkerNotRunning(WORKER_NOT_RUNNING)


def retry(session, order):
    """ "Try again": run the job for the order's current status again.

    Parts already made are reused by fingerprint (card #22), so it continues where it failed.
    """
    if order.status not in JOB_FOR_STATUS:
        raise ValueError(f'Nothing to try again: the order is "{order.status}".')
    send(session, JOB_FOR_STATUS[order.status], order)
