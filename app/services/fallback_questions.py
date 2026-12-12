"""
fallback_questions.py — hand-made questions, used when the AI director fails (D29).

If the AI's questions are broken twice (not JSON, wrong shape, or they break
the rules in check_questions), Rina gets these instead. She never sees a
broken form.

    questions = for_category("perfume", is_video=True)

There is one set per category: perfume, clothing, food. Every other category
uses the general "other" set. Videos also get one photo question.
Every set passes check_questions() (a test checks this).
"""
from app.services.director_shapes import Question


def for_category(category, is_video):
    """The hand-made questions for this category. A photo question is added for videos."""
    if category == "perfume":
        questions = perfume_questions()
    elif category == "clothing":
        questions = clothing_questions()
    elif category == "food":
        questions = food_questions()
    else:
        questions = other_questions()

    if is_video:
        questions.append(Question(id="q6", text="Add a close-up photo of the product (label or details).",
                                  type="photo"))
    return questions


def perfume_questions():
    return [
        Question(id="q1", text="Where should the bottle be?", type="choice",
                 options=["Gold studio", "Roses", "Moon night", "Wooden table"], default="Gold studio"),
        Question(id="q2", text="What feeling do you want?", type="choice",
                 options=["Calm and rich", "Fresh and light", "Festive"], default="Calm and rich"),
        Question(id="q3", text="What should we show?", type="multi",
                 options=["The label", "The cap", "The oil colour"], default=["The label"]),
        Question(id="q4", text="Show the old price crossed out?", type="yesno", default=False),
        Question(id="q5", text="Anything else to add?", type="text", default=""),
    ]


def clothing_questions():
    return [
        Question(id="q1", text="Where should the clothing be?", type="choice",
                 options=["Clean studio", "Home", "Outdoor", "Festive room"], default="Clean studio"),
        Question(id="q2", text="How should we show it?", type="choice",
                 options=["Laid flat", "On a hanger", "Folded"], default="Laid flat"),
        Question(id="q3", text="What should we show?", type="multi",
                 options=["The fabric", "The design", "The colour"], default=["The design"]),
        Question(id="q4", text="Show the old price crossed out?", type="yesno", default=False),
        Question(id="q5", text="Anything else to add?", type="text", default=""),
    ]


def food_questions():
    return [
        Question(id="q1", text="Where should the food be?", type="choice",
                 options=["Kitchen table", "Clean studio", "Family meal", "Festive table"], default="Kitchen table"),
        Question(id="q2", text="What feeling do you want?", type="choice",
                 options=["Fresh", "Homemade", "Festive"], default="Homemade"),
        Question(id="q3", text="What should we show?", type="multi",
                 options=["The packet", "The food itself", "The ingredients"], default=["The food itself"]),
        Question(id="q4", text="Show the old price crossed out?", type="yesno", default=False),
        Question(id="q5", text="Anything else to add?", type="text", default=""),
    ]


def other_questions():
    """The general set, for every category without its own set."""
    return [
        Question(id="q1", text="Where should the product be?", type="choice",
                 options=["Clean studio", "Home", "Outdoor", "Festive"], default="Clean studio"),
        Question(id="q2", text="What feeling do you want?", type="choice",
                 options=["Simple and clean", "Bright and happy", "Rich and premium"], default="Simple and clean"),
        Question(id="q3", text="What should we show most?", type="choice",
                 options=["The whole product", "A close-up detail", "How it is used"], default="The whole product"),
        Question(id="q4", text="Show the old price crossed out?", type="yesno", default=False),
        Question(id="q5", text="Anything else to add?", type="text", default=""),
    ]
