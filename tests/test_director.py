"""
test_director.py — checks the director's data shapes (and, from card #10, the director).

Run:  .venv/bin/pytest tests/test_director.py -v

A "shape" is a Pydantic class. It checks data that comes from OUTSIDE (the AI),
so a wrong answer is caught at once instead of breaking something later.
"""
import pytest
from pydantic import ValidationError

from app.models import Order
from app.services import fake_ai
from app.services.director import (Picture, Plan, Question, QuestionList, Shot, TextItem,
                                   check_questions)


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


# --- Card #10: check_questions() and the fake director -----------------------

def image_order(output_type="image"):
    return Order(output_type=output_type, category="perfume", place="facebook_post")


def video_order(quality="standard", length_seconds=10, output_type="video"):
    return Order(output_type=output_type, quality=quality, length_seconds=length_seconds,
                 category="perfume", place="reel")


def five_good_questions():
    """A small helper: 5 questions that pass every rule."""
    return [
        Question(id="q1", text="Where should it be?", type="choice", options=["Studio", "Roses"], default="Studio"),
        Question(id="q2", text="What mood?", type="choice", options=["Calm", "Bright"], default="Calm"),
        Question(id="q3", text="What to show?", type="multi", options=["Label", "Cap"], default=["Label"]),
        Question(id="q4", text="Show the old price?", type="yesno", default=False),
        Question(id="q5", text="Anything to add?", type="text", default=""),
    ]


# check_questions: the rules every question list must follow (spec 9.1)

def test_good_questions_pass_the_check():
    assert check_questions(five_good_questions(), is_video=False) is True


def test_too_few_questions_fail():
    assert check_questions(five_good_questions()[:4], is_video=False) is False


def test_too_many_questions_fail():
    questions = five_good_questions()
    questions.append(Question(id="q6", text="Q6?", type="text", default=""))
    questions.append(Question(id="q7", text="Q7?", type="text", default=""))
    assert check_questions(questions, is_video=False) is False


def test_choice_with_one_option_fails():
    questions = five_good_questions()
    questions[0].options = ["Studio"]
    assert check_questions(questions, is_video=False) is False


def test_question_without_default_fails():
    questions = five_good_questions()
    questions[3].default = None
    assert check_questions(questions, is_video=False) is False


def test_empty_question_text_fails():
    questions = five_good_questions()
    questions[4].text = "   "
    assert check_questions(questions, is_video=False) is False


def test_repeated_id_fails():
    questions = five_good_questions()
    questions[1].id = "q1"
    assert check_questions(questions, is_video=False) is False


def test_photo_question_only_for_video():
    questions = five_good_questions()
    questions.append(Question(id="q6", text="Add a close-up of the label.", type="photo"))
    assert check_questions(questions, is_video=True) is True
    assert check_questions(questions, is_video=False) is False


# The fake director: fixed answers, cost 0

def test_fake_questions_are_5_to_6_and_pass_the_check():
    for order in [image_order(), video_order()]:
        questions, cost = fake_ai.ask_questions(order, photos=[])
        assert 5 <= len(questions) <= 6
        assert check_questions(questions, is_video=(order.output_type == "video")) is True
        assert cost == 0


def test_image_questions_have_no_photo_question():
    questions, cost = fake_ai.ask_questions(image_order(), photos=[])
    for question in questions:
        assert question.type != "photo"


def test_video_questions_have_one_photo_question():
    questions, cost = fake_ai.ask_questions(video_order(), photos=[])
    photo_questions = [question for question in questions if question.type == "photo"]
    assert len(photo_questions) == 1


def test_fake_plan_shapes():
    # Image: 1 picture, no shots, no music
    plan, cost = fake_ai.write_plan(image_order(), photos=[])
    assert len(plan.pictures) == 1
    assert plan.shots == []
    assert plan.music is False
    assert cost == 0

    # Standard video: 5 s → 2 pictures, 8 s and 10 s → 3 pictures, no shots
    assert len(fake_ai.write_plan(video_order("standard", 5), photos=[])[0].pictures) == 2
    assert len(fake_ai.write_plan(video_order("standard", 8), photos=[])[0].pictures) == 3
    standard_10, cost = fake_ai.write_plan(video_order("standard", 10), photos=[])
    assert len(standard_10.pictures) == 3
    assert standard_10.shots == []
    assert standard_10.music is True

    # Pro video: 5 s → 1 shot of 5 s, 8 s → 2 shots of 4 s, 10 s → 2 shots of 5 s
    pro_5, cost = fake_ai.write_plan(video_order("pro", 5), photos=[])
    assert [shot.seconds for shot in pro_5.shots] == [5]
    pro_8, cost = fake_ai.write_plan(video_order("pro", 8), photos=[])
    assert [shot.seconds for shot in pro_8.shots] == [4, 4]
    pro_10, cost = fake_ai.write_plan(video_order("pro", 10), photos=[])
    assert [shot.seconds for shot in pro_10.shots] == [5, 5]
    assert len(pro_10.pictures) == 2               # one start picture per shot


def test_standard_picture_seconds_add_up_to_the_length():
    plan, cost = fake_ai.write_plan(video_order("standard", 8), photos=[])
    total = 0
    for picture in plan.pictures:
        total = total + picture.seconds
    assert round(total, 2) == 8


def test_only_ads_get_text():
    assert fake_ai.write_plan(image_order("image"), photos=[])[0].texts == []
    assert fake_ai.write_plan(video_order(output_type="video"), photos=[])[0].texts == []
    assert len(fake_ai.write_plan(image_order("image_ad"), photos=[])[0].texts) > 0
    assert len(fake_ai.write_plan(video_order(output_type="video_ad"), photos=[])[0].texts) > 0


def test_fake_image_prompt_includes_the_change():
    prompt, cost = fake_ai.write_image_prompt(video_order(), photos=[], changes="gold cap")
    assert "gold cap" in prompt
    assert cost == 0


def test_price_change_only_changes_the_texts():
    """'make the price bigger' must keep every picture the same, so they can be reused."""
    order = video_order(output_type="video_ad")
    plan, cost = fake_ai.write_plan(order, photos=[])
    new_plan, cost = fake_ai.apply_changes(order, plan, "make the price bigger", photos=[])

    assert new_plan.pictures == plan.pictures          # same pictures → reused later
    assert new_plan.texts != plan.texts                 # the text changed
    assert "make the price bigger" in new_plan.plan_text


def test_other_change_changes_the_pictures():
    order = video_order()
    plan, cost = fake_ai.write_plan(order, photos=[])
    new_plan, cost = fake_ai.apply_changes(order, plan, "use roses instead", photos=[])
    assert new_plan.pictures != plan.pictures


def test_apply_changes_does_not_change_the_old_plan():
    """The old plan must stay as it was (version 1 still uses it)."""
    order = video_order()
    plan, cost = fake_ai.write_plan(order, photos=[])
    old_prompt = plan.pictures[0].prompt
    fake_ai.apply_changes(order, plan, "use roses instead", photos=[])
    assert plan.pictures[0].prompt == old_prompt
