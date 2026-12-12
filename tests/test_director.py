"""
test_director.py — checks the director's data shapes (and, from card #10, the director).

Run:  .venv/bin/pytest tests/test_director.py -v

A "shape" is a Pydantic class. It checks data that comes from OUTSIDE (the AI),
so a wrong answer is caught at once instead of breaking something later.
"""
import pytest
from pydantic import ValidationError

from app.config import settings
from app.models import Order
from app.services import director, fake_ai, fallback_questions, openrouter
from app.services.director_shapes import (Picture, Plan, Question, QuestionList, Shot, TextItem,
                                          check_plan, check_questions, clean_questions,
                                          expected_counts, fill_missing_defaults)
from app.services.openrouter import BadAnswerError, OpenRouterError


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


# --- Card #11: the real director (with a FAKE OpenRouter) ---------------------
# These tests set DIRECTOR_ENGINE="openrouter", but replace openrouter.chat_json
# with a small fake function. So no internet and no cost.


def good_questions_dict():
    """What a good AI answer looks like for ask_questions."""
    questions = []
    for question in five_good_questions():
        questions.append(question.model_dump())
    return {"questions": questions}


def good_plan_dict():
    return {"plan_text": "A square picture.", "pictures": [{"id": "p1", "prompt": "Bottle on roses"}],
            "music": False}


class FakeChat:
    """A fake OpenRouter. Its chat_json() gives back the answers in `answers`,
    one per call, and remembers every call in `calls`.
    An answer can also be an error: then chat_json() raises it."""

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def chat_json(self, model, system, text, images, schema, strict=True, client=None):
        self.calls.append({"model": model, "system": system, "text": text, "strict": strict})
        answer = self.answers[len(self.calls) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer, 0.001


def use_fake_chat(monkeypatch, answers):
    """Switch to the real director, but with a fake chat_json."""
    monkeypatch.setattr(settings, "DIRECTOR_ENGINE", "openrouter")
    fake = FakeChat(answers)
    monkeypatch.setattr(openrouter, "chat_json", fake.chat_json)   # use the fake instead
    return fake


def test_fake_engine_uses_fake_ai():
    """With DIRECTOR_ENGINE=fake (the test default), no chat_json call is made."""
    questions, cost = director.ask_questions(video_order(), photos=[])
    assert len(questions) == 6
    assert cost == 0


def test_good_questions_first_try(monkeypatch):
    fake = use_fake_chat(monkeypatch, [good_questions_dict()])
    questions, cost = director.ask_questions(image_order(), photos=[])
    assert len(questions) == 5
    assert cost == 0.001
    assert len(fake.calls) == 1
    assert fake.calls[0]["model"] == settings.DIRECTOR_MODEL
    assert fake.calls[0]["strict"] is False


def test_good_json_on_second_try_works(monkeypatch):
    fake = use_fake_chat(monkeypatch, [{"wrong": 1}, good_questions_dict()])
    questions, cost = director.ask_questions(image_order(), photos=[])
    assert len(questions) == 5
    assert len(fake.calls) == 2
    assert cost == 0.002                        # both calls are paid for


def test_bad_questions_twice_use_fallback(monkeypatch):
    fake = use_fake_chat(monkeypatch, [{"wrong": 1}, {"wrong": 1}])
    questions, cost = director.ask_questions(image_order(), photos=[])
    assert len(fake.calls) == 2                 # asked exactly twice
    assert questions == fallback_questions.for_category("perfume", is_video=False)


def test_questions_that_fail_the_rules_twice_use_fallback(monkeypatch):
    """Good JSON, but only 2 questions: it breaks rule 1, so it counts as bad."""
    too_few = {"questions": good_questions_dict()["questions"][:2]}
    use_fake_chat(monkeypatch, [too_few, too_few])
    questions, cost = director.ask_questions(image_order(), photos=[])
    assert questions == fallback_questions.for_category("perfume", is_video=False)


def test_missing_choice_and_multi_defaults_get_the_first_option(monkeypatch):
    """Card #30, real run: the cheap model left out the default of choice and multi
    questions. We fill in the first option, so her AI questions are kept."""
    answer = good_questions_dict()
    answer["questions"][0]["default"] = None          # choice: ["Studio", "Roses"]
    answer["questions"][2]["default"] = None          # multi:  ["Label", "Cap"]
    fake = use_fake_chat(monkeypatch, [answer])
    questions, cost = director.ask_questions(image_order(), photos=[])
    assert len(fake.calls) == 1                       # no second try needed
    assert questions[0].text == "Where should it be?"  # the AI's questions, not the fallback
    assert questions[0].default == "Studio"
    assert questions[2].default == ["Label"]


def test_fill_missing_defaults_keeps_given_defaults():
    questions = five_good_questions()
    questions[0].default = "Roses"
    fill_missing_defaults(questions)
    assert questions[0].default == "Roses"            # she had a default: not changed
    assert questions[4].default == ""                 # a text default "" is kept, not replaced


def test_clean_questions_removes_junk_and_repeated_options():
    """Card #30, real run: the AI put "default: " and a repeated option in the list."""
    questions = five_good_questions()
    questions[0].options = ["Luxury", "Calm", " ", "default: ", "Luxury"]
    clean_questions(questions)
    assert questions[0].options == ["Luxury", "Calm"]


def test_clean_questions_removes_an_example_price_default():
    """Card #30, real run: the default "e.g., 499 BDT" could end up on her ad."""
    questions = five_good_questions()
    questions[4].default = "e.g., 499 BDT"
    clean_questions(questions)
    assert questions[4].default == ""


def test_clean_questions_keeps_a_real_text_default():
    questions = five_good_questions()
    questions[4].default = "Free delivery"
    clean_questions(questions)
    assert questions[4].default == "Free delivery"


def test_not_json_twice_uses_fallback(monkeypatch):
    use_fake_chat(monkeypatch, [BadAnswerError("not JSON"), BadAnswerError("not JSON")])
    questions, cost = director.ask_questions(image_order(), photos=[])
    assert questions == fallback_questions.for_category("perfume", is_video=False)


def test_network_error_is_not_retried_by_the_director(monkeypatch):
    """No internet is Celery's job (it waits and retries). The director passes it on."""
    fake = use_fake_chat(monkeypatch, [OpenRouterError("no internet")])
    with pytest.raises(OpenRouterError):
        director.ask_questions(image_order(), photos=[])
    assert len(fake.calls) == 1


def test_good_plan(monkeypatch):
    use_fake_chat(monkeypatch, [good_plan_dict()])
    plan, cost = director.write_plan(image_order(), photos=[])
    assert plan.pictures[0].prompt == "Bottle on roses"


def test_bad_plan_twice_raises_director_error(monkeypatch):
    fake = use_fake_chat(monkeypatch, [{"wrong": 1}, {"wrong": 1}])
    with pytest.raises(director.DirectorError) as error:
        director.write_plan(image_order(), photos=[])
    assert len(fake.calls) == 2
    assert "Please try again" in str(error.value)


def standard_plan_dict(seconds_list):
    """A Standard video plan with one picture per number in seconds_list."""
    pictures = []
    number = 1
    for seconds in seconds_list:
        pictures.append({"id": f"p{number}", "prompt": "Bottle on roses", "seconds": seconds, "effect": "zoom_in"})
        number = number + 1
    return {"plan_text": "A video.", "pictures": pictures, "music": True}


def test_plan_with_too_few_pictures_is_asked_again(monkeypatch):
    """Card #30, real run: 1 picture of 3.3 s for a 10 s video. Wrong count → ask once more."""
    fake = use_fake_chat(monkeypatch, [standard_plan_dict([3.3]), standard_plan_dict([4, 3, 3])])
    plan, cost = director.write_plan(video_order(length_seconds=10), photos=[])
    assert len(fake.calls) == 2
    assert len(plan.pictures) == 3
    assert cost == 0.002


def test_plan_with_wrong_count_twice_raises_director_error(monkeypatch):
    use_fake_chat(monkeypatch, [standard_plan_dict([3.3]), standard_plan_dict([3.3])])
    with pytest.raises(director.DirectorError):
        director.write_plan(video_order(length_seconds=10), photos=[])


def test_plan_seconds_that_do_not_add_up_are_shared_equally(monkeypatch):
    """3 pictures is right, but 1 + 1 + 1 is not 10 s: we fix it without asking again."""
    fake = use_fake_chat(monkeypatch, [standard_plan_dict([1, 1, 1])])
    plan, cost = director.write_plan(video_order(length_seconds=10), photos=[])
    assert len(fake.calls) == 1
    seconds = [picture.seconds for picture in plan.pictures]
    assert seconds == [10 / 3, 10 / 3, 10 / 3]


def test_plan_seconds_that_add_up_are_kept(monkeypatch):
    use_fake_chat(monkeypatch, [standard_plan_dict([4, 3, 3])])
    plan, cost = director.write_plan(video_order(length_seconds=10), photos=[])
    assert [picture.seconds for picture in plan.pictures] == [4, 3, 3]


def test_apply_changes_checks_the_plan_too(monkeypatch):
    fake = use_fake_chat(monkeypatch, [standard_plan_dict([10]), standard_plan_dict([5, 5])])
    old_plan = Plan.model_validate(standard_plan_dict([2.5, 2.5]))
    plan, cost = director.apply_changes(video_order(length_seconds=5), old_plan, "roses", photos=[])
    assert len(fake.calls) == 2
    assert len(plan.pictures) == 2


@pytest.mark.parametrize("output_type, quality, length, pictures, shots", [
    ("image", None, None, 1, 0),
    ("image_ad", None, None, 1, 0),
    ("video", "standard", 5, 2, 0),
    ("video_ad", "standard", 8, 3, 0),
    ("video", "standard", 10, 3, 0),
    ("video", "pro", 5, 1, 1),
    ("video", "pro", 8, 2, 2),
    ("video_ad", "pro", 10, 2, 2),
])
def test_expected_counts(output_type, quality, length, pictures, shots):
    order = Order(output_type=output_type, quality=quality, length_seconds=length)
    assert expected_counts(order) == (pictures, shots)


def test_every_fake_plan_passes_check_plan():
    """The fake director's plans must follow the same rules as the real AI's."""
    orders = [image_order(), image_order("image_ad")]
    for length in [5, 8, 10]:
        orders.append(video_order("standard", length))
        orders.append(video_order("pro", length))
    for order in orders:
        plan, cost = fake_ai.write_plan(order, photos=[])
        assert check_plan(plan, order) is True


def test_write_image_prompt(monkeypatch):
    fake = use_fake_chat(monkeypatch, [{"prompt": "The same bottle on a gold table"}])
    prompt, cost = director.write_image_prompt(video_order(), photos=[], changes="gold cap")
    assert prompt == "The same bottle on a gold table"
    assert "gold cap" in fake.calls[0]["system"]          # her change reached the AI


def test_apply_changes_sends_the_old_plan_and_the_change(monkeypatch):
    fake = use_fake_chat(monkeypatch, [good_plan_dict()])
    old_plan = Plan.model_validate(good_plan_dict())
    new_plan, cost = director.apply_changes(image_order(), old_plan, "use roses instead", photos=[])
    assert "use roses instead" in fake.calls[0]["system"]
    assert "Bottle on roses" in fake.calls[0]["system"]   # the old plan was sent too
    assert new_plan.plan_text == "A square picture."


def test_prompt_is_filled_with_the_order(monkeypatch):
    fake = use_fake_chat(monkeypatch, [good_questions_dict()])
    order = video_order()
    order.product_name = "Rose Attar"
    director.ask_questions(order, photos=[])
    system = fake.calls[0]["system"]
    assert "Rose Attar" in system
    assert "perfume" in system
    assert "reel" in system


def test_every_prompt_file_fills_with_no_slot_left():
    """Every {slot} in every prompt file must be one we know how to fill."""
    order = video_order()
    values = director.order_values(order, changes="gold cap", plan=None)
    for name in ["ask_questions", "image_prompt", "write_plan", "apply_changes"]:
        filled = director.fill_prompt(director.load_prompt(name), values)
        assert "{" not in filled, f"prompts/{name}.txt has a slot we do not fill"


# --- The hand-made fallback questions (D29) ---------------------------------

def test_every_fallback_set_passes_the_check():
    for category in ["perfume", "clothing", "food", "other"]:
        for is_video in [False, True]:
            questions = fallback_questions.for_category(category, is_video)
            assert check_questions(questions, is_video) is True, f"{category}, video={is_video}"


def test_unknown_category_uses_other():
    assert fallback_questions.for_category("garden tools", False) == fallback_questions.for_category("other", False)


def test_fallback_photo_question_only_for_video():
    image_types = [question.type for question in fallback_questions.for_category("food", False)]
    video_types = [question.type for question in fallback_questions.for_category("food", True)]
    assert "photo" not in image_types
    assert "photo" in video_types
