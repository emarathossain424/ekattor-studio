"""
test_worker.py — checks the Celery app and run_step, the safe wrapper around every background job.

Run:  .venv/bin/pytest tests/test_worker.py -v

These tests do not need Redis. They call run_step directly, like a worker would.
"""
import pytest

from app import worker
from app.db import new_session
from app.models import Order
from app.services.director import DirectorError
from app.services.openrouter import OpenRouterError
from app.services.video_engines.base import VideoError


def save_order(status="asking"):
    """A small helper: save a new order and return its id."""
    order = Order(output_type="image", category="perfume", place="facebook_post", status=status)
    with new_session() as session:
        session.add(order)
        session.commit()
        return order.id


def load_order(order_id):
    with new_session() as session:
        return session.get(Order, order_id)


# --- The Celery app ---------------------------------------------------------------

def test_celery_app_settings():
    assert worker.celery_app.conf.task_default_queue == "ai"
    assert worker.celery_app.conf.task_acks_late is True           # a crash mid-job gives the job back
    assert worker.celery_app.conf.worker_prefetch_multiplier == 1  # take one job at a time


# --- run_step: the good path -----------------------------------------------------

def test_run_step_sets_the_next_status_and_clears_busy():
    order_id = save_order("asking")

    def ask(session, order):
        return "waiting_answers"

    worker.run_step(order_id, ask, "Preparing your questions")

    order = load_order(order_id)
    assert order.status == "waiting_answers"
    assert order.busy is False
    assert order.error is None


def test_order_is_busy_while_the_work_runs():
    order_id = save_order()
    seen = {}

    def look(session, order):
        seen["busy"] = load_order(order.id).busy          # read it from the database, like the API would
        seen["step_text"] = load_order(order.id).step_text
        return "waiting_answers"

    worker.run_step(order_id, look, "Preparing your questions")

    assert seen["busy"] is True                            # a double click would get 409 now (card #5)
    assert seen["step_text"] == "Preparing your questions"


def test_a_new_step_clears_the_old_error():
    order_id = save_order()
    with new_session() as session:
        order = session.get(Order, order_id)
        order.error = "The AI service did not answer. Please try again."
        session.add(order)
        session.commit()

    def works(session, order):
        return "waiting_answers"

    worker.run_step(order_id, works, "Trying again")
    assert load_order(order_id).error is None


# --- run_step: when the work fails (Review Focus 5) ----------------------------

def test_crash_clears_busy_and_sets_simple_error():
    order_id = save_order("asking")

    def crash(session, order):
        raise KeyError("q7")                               # a bug: something we did not expect

    worker.run_step(order_id, crash, "Preparing your questions")

    order = load_order(order_id)
    assert order.busy is False                             # never stuck
    assert order.error == "Something went wrong. Please try again."
    assert order.status == "asking"                        # the status does not move


def test_our_own_errors_show_their_simple_message():
    for error in [DirectorError("The director could not plan this. Please try again."),
                  VideoError("Video maker is not running. Start ComfyUI, then try again.")]:
        order_id = save_order()

        def fail(session, order):
            raise error

        worker.run_step(order_id, fail, "Working")
        assert load_order(order_id).error == str(error)
        assert load_order(order_id).busy is False


def test_openrouter_error_is_raised_again_so_celery_can_retry():
    """A network problem: save the message, clear busy, and raise it again (card #24 retries it)."""
    order_id = save_order()

    def no_internet(session, order):
        raise OpenRouterError("The AI service did not answer. Please try again.")

    with pytest.raises(OpenRouterError):
        worker.run_step(order_id, no_internet, "Working")

    order = load_order(order_id)
    assert order.busy is False
    assert order.error == "The AI service did not answer. Please try again."


def test_changes_made_before_a_crash_are_not_half_saved():
    """If the work changed the order and then crashed, those changes are thrown away."""
    order_id = save_order("asking")

    def change_then_crash(session, order):
        order.product_name = "half done"
        raise KeyError("boom")

    worker.run_step(order_id, change_then_crash, "Working")
    assert load_order(order_id).product_name is None


def test_unknown_order_does_nothing():
    def never_called(session, order):
        raise AssertionError("must not run for a missing order")

    worker.run_step("nope1234", never_called, "Working")      # no error
