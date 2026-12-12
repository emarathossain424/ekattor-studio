"""
order_flow.py — the order steps (a "state machine").

An order is always in ONE status. Only some customer actions are allowed
in each status. This file is the one place that knows these rules.

Image and image ad:
    asking → waiting_answers → making_result → done

Video and video ad:
    asking → waiting_answers → making_preview → waiting_preview_ok → making_result → done

Campaign item that is not the lead (card #33):
    waiting_campaign → making_result → done

The API routes (cards #26, #27) use it like this:

    from app import order_flow
    order_flow.require(order, "answers")     # stops with FlowError if not allowed
"""

# --- The statuses (the same words as in the design doc, section 7.3) --------
ASKING = "asking"                            # the director is writing the questions
WAITING_ANSWERS = "waiting_answers"          # she is answering the questions
MAKING_PREVIEW = "making_preview"            # video: upgraded photos + plan + preview image
WAITING_PREVIEW_OK = "waiting_preview_ok"    # video: she checks the preview
MAKING_RESULT = "making_result"              # the final image or video is being made
DONE = "done"                                # the result is ready

# Campaign (card #33): an item that waits for the lead order's questions (and preview).
# No action is allowed in this status. At Generate it goes to MAKING_RESULT.
WAITING_CAMPAIGN = "waiting_campaign"


# --- The customer actions, and the status each one needs --------------------
# Example: "answers" (she sends her answers) is only allowed in WAITING_ANSWERS.
ACTIONS = {
    "answers": WAITING_ANSWERS,      # she sends her answers
    "photos": WAITING_ANSWERS,       # she uploads an angle photo the director asked for
    "preview": WAITING_PREVIEW_OK,   # she says "yes" to the preview, or asks for a change (video only)
    "edits": DONE,                   # she asks for a change to the finished result
}


class FlowError(Exception):
    """The action is not allowed now. The message is simple words for the customer."""


def is_video(order):
    """True for "video" and "video_ad" orders."""
    if order.output_type == "video":
        return True
    if order.output_type == "video_ad":
        return True
    return False


def allowed(order, action):
    """True if this action is allowed for this order right now."""
    # 1. While a worker is working, every action must wait. This stops double clicks.
    if order.busy:
        return False

    # 2. An action we do not know is never allowed.
    if action not in ACTIONS:
        return False

    # 3. Image orders have no preview step (D46).
    if action == "preview" and not is_video(order):
        return False

    # 4. The order must be in the status this action needs.
    needed_status = ACTIONS[action]
    return order.status == needed_status


def require(order, action):
    """Like allowed(), but stops with a FlowError (and a simple message) if not allowed."""
    if allowed(order, action):
        return

    if order.busy:
        raise FlowError("We are still working on your order. Please wait a moment.")
    raise FlowError("Your order is not ready for this step.")


def after_answers(order):
    """The next status after she sends her answers.

    Video: make the preview first.  Image: no preview, make the image (D46).
    """
    if is_video(order):
        return MAKING_PREVIEW
    return MAKING_RESULT
