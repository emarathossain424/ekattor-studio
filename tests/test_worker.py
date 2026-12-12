"""
test_worker.py — checks the Celery app and run_step, the safe wrapper around every background job.

Run:  .venv/bin/pytest tests/test_worker.py -v

These tests do not need Redis. They call run_step directly, like a worker would.
"""
import pytest
from PIL import Image

from app import worker
from app.db import new_session
from app.models import Order
from app.services import director, files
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


# --- Card #24: the 3 jobs, the 2 lines (queues), and "Try again" ---------------------
# "Eager" mode: Celery runs each job at once, inside the test, instead of sending it to
# Redis. So no Redis and no worker program are needed.

@pytest.fixture
def eager():
    """Run Celery jobs at once, inside the test (no Redis). Turned off again after the test."""
    worker.celery_app.conf.task_always_eager = True
    yield                                                   # the test runs here
    worker.celery_app.conf.task_always_eager = False


def order_with_photo(session, output_type="image", status="asking", quality=None, length_seconds=None,
                     place="facebook_post"):
    """A small helper: a saved order with one photo."""
    order = Order(output_type=output_type, category="perfume", place=place, status=status,
                  quality=quality, length_seconds=length_seconds)
    session.add(order)
    session.commit()
    path = files.order_dir(order.id) / "photo_1.png"
    Image.new("RGB", (400, 600), "orange").save(path)
    files.add_file(session, order.id, "photo", path)
    return order


def test_ask_questions_task_moves_to_waiting_answers(eager):
    with new_session() as session:
        order = order_with_photo(session, status="asking")
        worker.send(session, worker.ask_questions_task, order)
        order_id = order.id

    order = load_order(order_id)
    assert order.status == "waiting_answers"
    assert len(order.questions) == 5                          # the fake director: 5 for an image
    assert order.questions[0]["id"] == "q1"
    assert order.busy is False


def test_preview_task_makes_the_preview(eager):
    with new_session() as session:
        order = order_with_photo(session, "video", "making_preview", "standard", 10, "reel")
        worker.send(session, worker.preview_task, order)
        order_id = order.id

    order = load_order(order_id)
    assert order.status == "waiting_preview_ok"
    with new_session() as session:
        assert len(files.rows_of_kind(session, order_id, "preview_image")) == 1


def test_preview_change_uses_the_pending_change_and_clears_it(eager):
    with new_session() as session:
        order = order_with_photo(session, "video", "making_preview", "standard", 10, "reel")
        worker.send(session, worker.preview_task, order)

        order = session.get(Order, order.id)
        order.pending_changes = "use roses instead"
        order.status = "making_preview"
        session.add(order)
        session.commit()
        worker.send(session, worker.preview_task, order)
        order_id = order.id

    order = load_order(order_id)
    assert "use roses instead" in order.plan["plan_text"]
    assert order.pending_changes is None                      # done, so cleared


def test_image_result_task_writes_the_plan_first(eager):
    """Images have no plan screen: the job writes the plan, then makes the image (D46)."""
    with new_session() as session:
        order = order_with_photo(session, "image_ad", "making_result", place="meta_ad")
        worker.send(session, worker.make_result_task, order)
        order_id = order.id

    order = load_order(order_id)
    assert order.status == "done"
    assert order.current_version == 1
    assert order.plan is not None


def test_edit_applies_the_change_and_makes_version_2(eager):
    with new_session() as session:
        order = order_with_photo(session, "image_ad", "making_result", place="meta_ad")
        worker.send(session, worker.make_result_task, order)

        order = session.get(Order, order.id)
        order.pending_changes = "make the price bigger"
        order.status = "making_result"
        session.add(order)
        session.commit()
        worker.send(session, worker.make_result_task, order)
        order_id = order.id

    order = load_order(order_id)
    assert order.current_version == 2
    assert "make the price bigger" in order.plan["plan_text"]
    assert order.pending_changes is None


# --- Which line (queue) a job goes to ----------------------------------------------

class RememberSend:
    """Stands in for task.apply_async: remembers where the job would go, does not run it."""

    def __init__(self):
        self.calls = []

    def apply_async(self, args=None, queue=None):
        self.calls.append({"args": args, "queue": queue})


def test_pro_result_goes_to_video_queue(monkeypatch):
    remember = RememberSend()
    monkeypatch.setattr(worker.make_result_task, "apply_async", remember.apply_async)

    with new_session() as session:
        order = order_with_photo(session, "video", "making_result", "pro", 10, "reel")
        worker.send(session, worker.make_result_task, order)
        order_id = order.id

    assert remember.calls == [{"args": [order_id], "queue": "video"}]


def test_everything_else_goes_to_ai_queue(monkeypatch):
    remember = RememberSend()
    monkeypatch.setattr(worker.make_result_task, "apply_async", remember.apply_async)
    monkeypatch.setattr(worker.preview_task, "apply_async", remember.apply_async)

    with new_session() as session:
        standard = order_with_photo(session, "video", "making_result", "standard", 10, "reel")
        worker.send(session, worker.make_result_task, standard)
        pro = order_with_photo(session, "video", "making_preview", "pro", 10, "reel")
        worker.send(session, worker.preview_task, pro)          # a Pro PREVIEW is a picture, not video

    assert remember.calls[0]["queue"] == "ai"
    assert remember.calls[1]["queue"] == "ai"


def test_send_marks_the_order_busy_at_once(monkeypatch):
    """Busy is set BEFORE the job is in the line, so a fast double click already gets 409."""
    remember = RememberSend()
    monkeypatch.setattr(worker.ask_questions_task, "apply_async", remember.apply_async)
    with new_session() as session:
        order = order_with_photo(session)
        worker.send(session, worker.ask_questions_task, order)
        order_id = order.id
    assert load_order(order_id).busy is True


# --- "Try again" --------------------------------------------------------------------

def test_retry_picks_the_job_from_the_status(monkeypatch):
    remember = RememberSend()
    monkeypatch.setattr(worker.preview_task, "apply_async", remember.apply_async)

    with new_session() as session:
        order = order_with_photo(session, "video", "making_preview", "standard", 10, "reel")
        order.error = "The AI service did not answer. Please try again."
        worker.retry(session, order)

    assert len(remember.calls) == 1                           # the preview job was sent again


def test_retry_needs_a_working_status():
    with new_session() as session:
        order = order_with_photo(session, status="done")
        with pytest.raises(ValueError):
            worker.retry(session, order)


def test_network_errors_are_retried_by_celery(eager, monkeypatch):
    """No internet twice, then it works: Celery tries again by itself (2 more times)."""
    calls = []
    real_ask = director.ask_questions

    def flaky_ask(order, photos):
        calls.append(1)
        if len(calls) <= 2:
            raise OpenRouterError("The AI service did not answer. Please try again.")
        return real_ask(order, photos)

    monkeypatch.setattr(director, "ask_questions", flaky_ask)
    monkeypatch.setattr(worker, "RETRY_WAIT_SECONDS", 0)       # do not really wait in the test

    with new_session() as session:
        order = order_with_photo(session, status="asking")
        worker.send(session, worker.ask_questions_task, order)
        order_id = order.id

    assert len(calls) == 3
    assert load_order(order_id).status == "waiting_answers"
    assert load_order(order_id).error is None
