"""
director_shapes.py — the SHAPES of what the AI director sends back (card #9),
and the rules for a question list (card #10).

Each shape is a Pydantic class. When the AI answers with JSON, we turn it
into these classes. If the AI sends something wrong (a missing field, an
unknown question type), Pydantic stops it at once with a ValidationError.

    question_list = QuestionList.model_validate(answer_from_ai)   # a dict → checked classes
    plan = Plan.model_validate(answer_from_ai)

Why a separate file: director.py, fake_ai.py and fallback_questions.py all
need these shapes. If the shapes lived in director.py, director.py and
fake_ai.py would import each other (a "circular import"), and Python fails.
Now every file imports the shapes from here, and nothing imports in a circle.
"""
from typing import Literal

from pydantic import BaseModel


# --- Questions --------------------------------------------------------------

class Question(BaseModel):
    """One question for the customer. React draws the right input from `type`.

    type     React shows
    choice   chips, pick one         default = one word, for example "Gold studio"
    multi    chips, pick many        default = a list, for example ["Roses", "Gold"]
    yesno    a toggle                default = True or False
    text     a small text box        default = a word or ""
    photo    an upload button        no default (she can always skip it). Video only.
    """
    id: str                                                   # for example "q1"
    text: str                                                 # the question, in her language
    type: Literal["choice", "multi", "yesno", "text", "photo"]
    options: list[str] = []                                   # only for choice and multi
    default: str | list[str] | bool | None = None             # the answer if she skips it


class QuestionList(BaseModel):
    """The AI's whole answer when it asks questions.

    The AI must answer with ONE JSON object, not a bare list, so the
    questions sit inside it:  {"questions": [ {...}, {...} ]}
    """
    questions: list[Question]


class ImagePrompt(BaseModel):
    """The AI's answer when it writes one image prompt:  {"prompt": "..."}"""
    prompt: str


# --- The plan ----------------------------------------------------------------

class TextItem(BaseModel):
    """One line of text our code draws on the image or video (never the AI, D42).
    Example: "Eid offer 30% off" at the bottom, size 56."""
    text: str
    place: Literal["top", "center", "bottom"]
    size: int                                                 # font size in pixels


class Picture(BaseModel):
    """One picture the image model will make.

    It is the final image (Image), a scene picture (Standard video),
    or the start picture of a shot (Pro video).
    """
    id: str                                                   # for example "p1"
    prompt: str                                               # what to draw, for the image model
    seconds: float = 0                                        # Standard video: how long it is shown
    effect: str = ""                                          # Standard video: "zoom_in", "pan_left"...


class Shot(BaseModel):
    """One moving clip of a Pro video. It starts from one picture."""
    id: str                                                   # for example "s1"
    picture_id: str                                           # which Picture it starts from
    video_prompt: str                                         # how it moves, for the video model
    seconds: float


class Plan(BaseModel):
    """The whole plan for one image or video."""
    plan_text: str                                            # plain words for the customer
    pictures: list[Picture]
    shots: list[Shot] = []                                    # Pro video only
    texts: list[TextItem] = []                                # ads only: name, price, offer...
    music: bool                                               # no default: the AI must always say


# --- The rules for a question list (spec 9.1) --------------------------------

# How many questions the director must ask (D66). Later these can become settings.
MIN_QUESTIONS = 5
MAX_QUESTIONS = 6
# How many chips a choice or multi question may have.
MIN_OPTIONS = 2
MAX_OPTIONS = 6


def clean_questions(questions):
    """Remove small mistakes the AI makes in its questions (card #30, first real run).

    1. Options: drop empty ones, ones that start with "default", and repeats.
           ["Luxury", "Calm", "default: ", "Luxury"]  →  ["Luxury", "Calm"]
    2. A text default that is only an example ("e.g., 499 BDT") becomes "".
       Otherwise, if she skips the question, a made-up price could end up on her ad.
    """
    for question in questions:
        question.options = clean_options(question.options)

        if question.type == "text" and is_example(question.default):
            question.default = ""


def clean_options(options):
    """The options without empty ones, "default..." ones and repeats."""
    clean = []
    for option in options:
        option = option.strip()
        if option == "":
            continue
        if option.lower().startswith("default"):
            continue
        if option in clean:
            continue                        # a repeat: we have it already
        clean.append(option)
    return clean


def is_example(default):
    """True if a text default is only an example, like "e.g., 499 BDT"."""
    if not isinstance(default, str):        # isinstance: "is it a str?"
        return False
    start = default.strip().lower()
    return start.startswith("e.g") or start.startswith("eg.") or start.startswith("example")


def fill_missing_defaults(questions):
    """Give a default to every choice or multi question that has none.

    Card #30 (first real run): the cheap AI model often leaves out the default of
    choice and multi questions, although the prompt asks for it. The questions
    themselves are good, so we fill in the first option instead of throwing them away.

        choice  options ["Roses", "Gold"], no default  →  default "Roses"
        multi   options ["Label", "Cap"],  no default  →  default ["Label"]

    Other types are not changed: a missing yesno or text default still breaks rule 5.
    """
    for question in questions:
        if question.default is not None:
            continue                        # it has a default: keep it
        if len(question.options) == 0:
            continue                        # nothing to pick from
        if question.type == "choice":
            question.default = question.options[0]
        if question.type == "multi":
            question.default = [question.options[0]]


def check_questions(questions, is_video):
    """True if the question list follows every rule. False if any rule is broken.

    The rules:
      1. 5 or 6 questions
      2. no empty question text
      3. no repeated ids, and no repeated question texts
      4. choice and multi have 2 to 6 options
      5. every question except "photo" has a default
      6. "photo" questions only for videos
    """
    # Rule 1
    if len(questions) < MIN_QUESTIONS or len(questions) > MAX_QUESTIONS:
        return False

    seen_ids = []
    seen_texts = []
    for question in questions:
        # Rule 2 (strip() removes spaces, so "   " counts as empty)
        if question.text.strip() == "":
            return False

        # Rule 3
        if question.id in seen_ids or question.text in seen_texts:
            return False
        seen_ids.append(question.id)
        seen_texts.append(question.text)

        # Rule 4
        if question.type == "choice" or question.type == "multi":
            if len(question.options) < MIN_OPTIONS or len(question.options) > MAX_OPTIONS:
                return False

        # Rule 5
        if question.type != "photo" and question.default is None:
            return False

        # Rule 6
        if question.type == "photo" and not is_video:
            return False

    return True


# --- The rules for a plan (card #30) -----------------------------------------
# The first real run: the AI planned 1 picture of 3.3 s for a 10 s video, so the
# video was only 3.3 s long. These rules are the same as in prompts/write_plan.txt.

# A small difference in the seconds (for example 9.99 instead of 10) is fine.
SECONDS_TOLERANCE = 0.1


def expected_counts(order):
    """How many pictures and shots the plan for this order must have. Return (pictures, shots).

    image, image_ad          1 picture, no shots
    Standard video           2 pictures for 5 s, 3 for 8 or 10 s, no shots
    Pro video                1 shot for 5 s, 2 for 8 or 10 s, one start picture per shot
    """
    if order.output_type == "image" or order.output_type == "image_ad":
        return 1, 0

    if order.quality == "pro":
        if order.length_seconds == 5:
            return 1, 1
        return 2, 2

    if order.length_seconds == 5:
        return 2, 0
    return 3, 0


def check_plan(plan, order):
    """True if the plan has the right number of pictures and shots for the order."""
    pictures, shots = expected_counts(order)
    if len(plan.pictures) != pictures:
        return False
    if len(plan.shots) != shots:
        return False
    return True


def fix_scene_seconds(plan, order):
    """Standard video: make the scene seconds add up to the video length.

    If they do not add up (or one is 0 or less), share the length equally:
        10 s, 3 pictures with 1 + 1 + 1  →  3.33 + 3.33 + 3.33
    Images and Pro videos are not changed.
    """
    if order.output_type == "image" or order.output_type == "image_ad":
        return
    if order.quality == "pro":
        return

    total = 0
    has_bad_seconds = False
    for picture in plan.pictures:
        total = total + picture.seconds
        if picture.seconds <= 0:
            has_bad_seconds = True

    if abs(total - order.length_seconds) <= SECONDS_TOLERANCE and not has_bad_seconds:
        return                              # they add up: keep the AI's seconds

    share = order.length_seconds / len(plan.pictures)
    for picture in plan.pictures:
        picture.seconds = share
