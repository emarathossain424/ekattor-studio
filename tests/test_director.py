"""
test_director.py — checks the director's data shapes (and, from card #10, the director).

Run:  .venv/bin/pytest tests/test_director.py -v

A "shape" is a Pydantic class. It checks data that comes from OUTSIDE (the AI),
so a wrong answer is caught at once instead of breaking something later.
"""
import pytest
from pydantic import ValidationError

from app.services.director import Picture, Plan, Question, QuestionList, Shot, TextItem


# --- Card #9: the shapes ----------------------------------------------------

def test_good_question_is_accepted():
    question = Question(id="q1", text="Where should the bottle be?", type="choice",
                        options=["Gold studio", "Roses", "Moon night"], default="Gold studio")
    assert question.type == "choice"
    assert question.options[0] == "Gold studio"


def test_question_defaults():
    """A text question needs no options. options starts as an empty list."""
    question = Question(id="q2", text="Anything to add?", type="text", default="")
    assert question.options == []


def test_photo_question_needs_no_default():
    question = Question(id="q6", text="Add a close-up of the label.", type="photo")
    assert question.default is None


def test_every_question_type_is_accepted():
    for question_type in ["choice", "multi", "yesno", "text", "photo"]:
        Question(id="q1", text="A question?", type=question_type)      # no error


def test_wrong_question_type_is_refused():
    """Only the 5 known types are allowed. The AI cannot invent a new one."""
    with pytest.raises(ValidationError):
        Question(id="q1", text="Pick a colour", type="slider")


def test_default_can_be_text_list_or_yes_no():
    """choice/text → a word, multi → a list of words, yesno → True or False."""
    assert Question(id="q1", text="?", type="choice", default="Roses").default == "Roses"
    assert Question(id="q2", text="?", type="multi", default=["Roses", "Gold"]).default == ["Roses", "Gold"]
    assert Question(id="q3", text="?", type="yesno", default=True).default is True


def test_question_list_from_ai_json():
    """The AI sends one JSON object. model_validate turns a dict into checked classes."""
    answer_from_ai = {"questions": [
        {"id": "q1", "text": "Where should the bottle be?", "type": "choice",
         "options": ["Gold studio", "Roses"], "default": "Gold studio"},
        {"id": "q2", "text": "Show the old price crossed out?", "type": "yesno", "default": True},
    ]}
    question_list = QuestionList.model_validate(answer_from_ai)
    assert len(question_list.questions) == 2
    assert question_list.questions[1].default is True


def test_text_item_place_is_limited():
    TextItem(text="30% off", place="bottom", size=48)                  # no error
    with pytest.raises(ValidationError):
        TextItem(text="30% off", place="left", size=48)


def good_video_plan_dict():
    """A small helper: a Pro video plan, the way the AI would send it."""
    return {
        "plan_text": "A 10-second tall video for Reels. The bottle on a gold table, slow light.",
        "pictures": [
            {"id": "p1", "prompt": "The same bottle on a gold table, warm light"},
            {"id": "p2", "prompt": "Close-up of the label, soft focus behind"},
        ],
        "shots": [
            {"id": "s1", "picture_id": "p1", "video_prompt": "Slow push in", "seconds": 5},
            {"id": "s2", "picture_id": "p2", "video_prompt": "Light moves across the glass", "seconds": 5},
        ],
        "texts": [{"text": "Eid offer 30% off", "place": "bottom", "size": 56}],
        "music": True,
    }


def test_good_plan_dict_is_accepted():
    plan = Plan.model_validate(good_video_plan_dict())
    assert len(plan.pictures) == 2
    assert plan.shots[0].picture_id == "p1"
    assert plan.texts[0].text == "Eid offer 30% off"
    assert plan.music is True


def test_image_plan_needs_no_shots_or_texts():
    """An image plan has 1 picture. Shots and texts start as empty lists."""
    plan = Plan(plan_text="A square post.", pictures=[Picture(id="p1", prompt="Bottle on roses")],
                music=False)
    assert plan.shots == []
    assert plan.texts == []
    assert plan.pictures[0].seconds == 0      # defaults
    assert plan.pictures[0].effect == ""


def test_plan_with_a_wrong_question_type_inside_is_refused():
    """The card's 'done when' check: bad data deep inside is still caught."""
    with pytest.raises(ValidationError):
        QuestionList.model_validate({"questions": [{"id": "q1", "text": "?", "type": "dance"}]})


def test_plan_missing_a_field_is_refused():
    """music has no default, so the AI must always say it."""
    plan_dict = good_video_plan_dict()
    del plan_dict["music"]
    with pytest.raises(ValidationError):
        Plan.model_validate(plan_dict)


def test_shot_seconds_text_becomes_a_number():
    """Pydantic turns "5" into 5.0 when the field is a float."""
    shot = Shot(id="s1", picture_id="p1", video_prompt="Slow push in", seconds="5")
    assert shot.seconds == 5.0
