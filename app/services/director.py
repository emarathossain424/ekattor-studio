"""
director.py — the AI director's 4 jobs.

The director looks at her photo and the order, asks her questions, then writes
the plan and the prompts for the image model. Its instructions are plain text
files in prompts/ (so you can improve them without touching Python).

    questions, cost = ask_questions(order, photos)
    plan, cost      = write_plan(order, photos)
    prompt, cost    = write_image_prompt(order, photos, changes)
    new_plan, cost  = apply_changes(order, plan, changes, photos)

Which director runs is a setting:
    DIRECTOR_ENGINE=fake        → fake_ai.py: fixed answers, cost 0 (the default)
    DIRECTOR_ENGINE=openrouter  → the real AI (settings.DIRECTOR_MODEL)

When the AI's answer is bad (not JSON, the wrong shape, or it breaks a rule), we ask
ONE more time. The rules: check_questions and check_plan in director_shapes.py.
If it is bad again:
    - questions → Rina gets the hand-made questions (fallback_questions.py)
    - other jobs → DirectorError with a simple message

A network problem (OpenRouterError) is NOT retried here. It is passed on,
and Celery waits and tries again later (card #24).
"""
from pydantic import ValidationError

from app import order_flow
from app.config import PROMPTS_DIR, settings
from app.services import fake_ai, fallback_questions, openrouter
from app.services.director_shapes import (ImagePrompt, Plan, QuestionList, check_plan,
                                          check_questions, clean_questions,
                                          fill_missing_defaults, fix_scene_seconds)

# How many times we ask the AI before we give up: the first try + one more.
TRIES = 2

# The short message sent with the photos. The real instructions are in the prompt file.
USER_MESSAGE = "Here are the product photos. Follow the instructions and answer in JSON only."


class DirectorError(Exception):
    """The director could not do its job, even after asking twice."""


# --- The 4 jobs ---------------------------------------------------------------

def ask_questions(order, photos):
    """5 or 6 questions for Rina. Return (questions, cost)."""
    if settings.DIRECTOR_ENGINE == "fake":
        return fake_ai.ask_questions(order, photos)

    is_video = order_flow.is_video(order)
    values = order_values(order, changes=None, plan=None)
    total_cost = 0

    for attempt in range(TRIES):
        question_list, cost = ask_once("ask_questions", values, photos, QuestionList)
        total_cost = total_cost + cost
        if question_list is None:
            continue                       # the wrong shape: ask again

        # Fix the small mistakes the cheap model makes (card #30): junk options,
        # example defaults like "e.g., 499 BDT", and missing defaults.
        clean_questions(question_list.questions)
        fill_missing_defaults(question_list.questions)

        # A good answer must have the right shape AND follow the rules.
        if check_questions(question_list.questions, is_video):
            return question_list.questions, total_cost

    # Bad twice: use the hand-made questions, so she never sees a broken form.
    questions = fallback_questions.for_category(order.category, is_video)
    return questions, total_cost


def write_plan(order, photos):
    """The plan for the image or video. Return (plan, cost)."""
    if settings.DIRECTOR_ENGINE == "fake":
        return fake_ai.write_plan(order, photos)

    values = order_values(order, changes=None, plan=None)
    return ask_for_plan("write_plan", values, photos, order)


def write_image_prompt(order, photos, changes):
    """One prompt for the image model (the preview, or the final image). Return (text, cost)."""
    if settings.DIRECTOR_ENGINE == "fake":
        return fake_ai.write_image_prompt(order, photos, changes)

    values = order_values(order, changes=changes, plan=None)
    answer, cost = ask_with_one_more_try("image_prompt", values, photos, ImagePrompt)
    return answer.prompt, cost


def apply_changes(order, plan, changes, photos):
    """A new plan with her change. Return (new plan, cost)."""
    if settings.DIRECTOR_ENGINE == "fake":
        return fake_ai.apply_changes(order, plan, changes, photos)

    values = order_values(order, changes=changes, plan=plan)
    return ask_for_plan("apply_changes", values, photos, order)


# --- Asking the AI ----------------------------------------------------------

def ask_with_one_more_try(prompt_name, values, photos, shape):
    """Ask the AI. If the answer is bad, ask once more. Bad twice → DirectorError."""
    total_cost = 0
    for attempt in range(TRIES):
        answer, cost = ask_once(prompt_name, values, photos, shape)
        total_cost = total_cost + cost
        if answer is not None:
            return answer, total_cost

    raise DirectorError("The director could not plan this. Please try again.")


def ask_for_plan(prompt_name, values, photos, order):
    """Ask the AI for a plan. Return (plan, cost).

    A plan with the wrong shape, or the wrong number of pictures or shots, gets one
    more try. Bad twice → DirectorError. Seconds that do not add up are fixed for free.
    """
    total_cost = 0
    for attempt in range(TRIES):
        plan, cost = ask_once(prompt_name, values, photos, Plan)
        total_cost = total_cost + cost
        if plan is None:
            continue                       # the wrong shape: ask again
        if not check_plan(plan, order):
            continue                       # the wrong number of pictures or shots (card #30)

        fix_scene_seconds(plan, order)
        return plan, total_cost

    raise DirectorError("The director could not plan this. Please try again.")


def ask_once(prompt_name, values, photos, shape):
    """Ask the AI one time. Return (the checked answer, cost), or (None, cost) if it was bad.

    shape is the Pydantic class the answer must fit, for example Plan.
    """
    system = fill_prompt(load_prompt(prompt_name), values)

    # 1. Ask. strict=False: the AI follows the shape, and Pydantic checks it below.
    try:
        answer_dict, cost = openrouter.chat_json(
            model=settings.DIRECTOR_MODEL,
            system=system,
            text=USER_MESSAGE,
            images=photos,
            schema=shape.model_json_schema(),
            strict=False,
        )
    except openrouter.BadAnswerError:
        return None, 0                 # not JSON at all (OpenRouter does not tell us the cost here)

    # 2. Check the shape.
    try:
        answer = shape.model_validate(answer_dict)
    except ValidationError:
        return None, cost              # JSON, but the wrong shape

    return answer, cost


# --- The prompt files -------------------------------------------------------

def load_prompt(name):
    """Read prompts/<name>.txt, for example prompts/write_plan.txt."""
    path = PROMPTS_DIR / f"{name}.txt"
    return path.read_text()


def fill_prompt(template, values):
    """Put the order's values into the {slots} of a prompt.

    Example: "Category: {category}" with values {"category": "perfume"}
             becomes "Category: perfume".
    """
    filled = template
    for name in values:
        slot = "{" + name + "}"
        filled = filled.replace(slot, values[name])
    return filled


def order_values(order, changes, plan):
    """All the values the prompt files may use, as text."""
    return {
        "product_name": order.product_name or "(not given)",
        "description": order.description or "(not given)",
        "category": order.category,
        "occasion": order.occasion,
        "place": order.place,
        "output_type": order.output_type,
        "quality": order.quality or "(not a video)",
        "length_seconds": str(order.length_seconds) if order.length_seconds else "(not a video)",
        "answers": answers_as_text(order.answers),
        "changes": changes or "(none)",
        "plan": plan.model_dump_json(indent=2) if plan else "(none)",
    }


def answers_as_text(answers):
    """Her answers, one per line. Example: "q1: Gold studio"."""
    if not answers:
        return "(none)"
    lines = []
    for question_id in answers:
        lines.append(f"{question_id}: {answers[question_id]}")
    return "\n".join(lines)
