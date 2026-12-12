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
