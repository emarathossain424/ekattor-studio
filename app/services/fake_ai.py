"""
fake_ai.py — a FAKE director. No AI, no internet, cost 0.

It gives fixed questions and fixed plans with the right shape for each order:
image, Standard video or Pro video, and the video length. So the whole flow
(questions → preview → result) can run for free in tests and while learning.

It has the same 4 jobs, with the same inputs and outputs, as the real
director (card #11). Each job returns (result, cost), and the cost is always 0.

The real director uses it when the setting says so:   DIRECTOR_ENGINE=fake
"""
from app import order_flow
from app.services.director_shapes import Picture, Plan, Question, Shot, TextItem

# Standard video: the camera moves for each scene picture, in this order.
EFFECTS = ["zoom_in", "pan_left", "zoom_out"]


# --- Job 1: ask the questions ------------------------------------------------

def ask_questions(order, photos):
    """5 fixed questions, plus a photo question for videos (6 in total)."""
    questions = [
        Question(id="q1", text="Where should the product be?", type="choice",
                 options=["Gold studio", "Roses", "Moon night"], default="Gold studio"),
        Question(id="q2", text="What feeling do you want?", type="choice",
                 options=["Calm and rich", "Bright and happy"], default="Calm and rich"),
        Question(id="q3", text="What should we show?", type="multi",
                 options=["The label", "The cap", "The colour"], default=["The label"]),
        Question(id="q4", text="Show the old price crossed out?", type="yesno", default=False),
        Question(id="q5", text="Anything else to add?", type="text", default=""),
    ]

    if order_flow.is_video(order):
        questions.append(Question(id="q6", text="Please add a close-up of the label.", type="photo"))

    return questions, 0


# --- Job 2: write the prompt for one picture ---------------------------------

def write_image_prompt(order, photos, changes):
    """A fixed prompt. If she asked for a change, it is added at the end."""
    prompt = "Keep the product exactly as in the photo. Place it in a clean studio with warm light."
    if changes:
        prompt = prompt + " Change: " + changes
    return prompt, 0


# --- Job 3: write the plan ---------------------------------------------------

def write_plan(order, photos):
    """A fixed plan with the right shape for this order."""
    if not order_flow.is_video(order):
        plan = make_image_plan()
    elif order.quality == "pro":
        plan = make_pro_video_plan(get_length(order))
    else:
        plan = make_standard_video_plan(get_length(order))

    # Only ads get text drawn on them (spec 2.5).
    if order.output_type == "image_ad" or order.output_type == "video_ad":
        product_name = order.product_name or "Your product"
        plan.texts = [TextItem(text=product_name, place="bottom", size=56)]

    return plan, 0


def get_length(order):
    """The video length in seconds. 10 if it is missing."""
    if order.length_seconds is None:
        return 10
    return order.length_seconds


def make_image_plan():
    """Image: 1 picture, no shots, no music."""
    picture = Picture(id="p1", prompt="The same product in a clean studio, warm light")
    return Plan(plan_text="A square picture of your product in a warm studio.",
                pictures=[picture], music=False)


def make_standard_video_plan(length):
    """Standard video: 2 scene pictures for 5 s, 3 for 8 or 10 s.
    The seconds are shared equally, and each picture gets a camera move."""
    if length == 5:
        picture_count = 2
    else:
        picture_count = 3
    seconds_each = length / picture_count

    pictures = []
    for number in range(1, picture_count + 1):          # 1, 2, (3)
        picture = Picture(id=f"p{number}", prompt=f"Scene {number}: the same product, warm light",
                          seconds=seconds_each, effect=EFFECTS[number - 1])
        pictures.append(picture)

    return Plan(plan_text=f"A {length}-second tall video with {picture_count} scenes and music.",
                pictures=pictures, music=True)


def make_pro_video_plan(length):
    """Pro video: one start picture per shot.
    5 s = 1 shot of 5 s, 8 s = 2 shots of 4 s, 10 s = 2 shots of 5 s."""
    if length == 5:
        shot_seconds = [5]
    elif length == 8:
        shot_seconds = [4, 4]
    else:
        shot_seconds = [5, 5]

    pictures = []
    shots = []
    number = 1
    for seconds in shot_seconds:
        picture = Picture(id=f"p{number}", prompt=f"Start of shot {number}: the same product, warm light")
        shot = Shot(id=f"s{number}", picture_id=picture.id, video_prompt="Slow push in, soft light moves across the glass.",
                    seconds=seconds)
        pictures.append(picture)
        shots.append(shot)
        number = number + 1

    return Plan(plan_text=f"A {length}-second tall video with {len(shots)} moving shots and music.",
                pictures=pictures, shots=shots, music=True)


# --- Job 4: change the plan --------------------------------------------------

def apply_changes(order, plan, changes, photos):
    """A new plan with her change. The old plan is NOT changed (version 1 still uses it).

    If the change is about the price, only the text changes, so every picture
    stays the same and can be reused for free (card #22).
    Any other change goes into the picture prompts, so the pictures are made again.
    """
    # A deep copy: a new plan, with new pictures and texts inside it.
    new_plan = plan.model_copy(deep=True)
    new_plan.plan_text = plan.plan_text + " Change: " + changes

    if "price" in changes.lower():
        if new_plan.texts == []:
            new_plan.texts = [TextItem(text="Price", place="bottom", size=56)]
        for text_item in new_plan.texts:
            text_item.size = text_item.size + 8        # bigger text
    else:
        for picture in new_plan.pictures:
            picture.prompt = picture.prompt + " (" + changes + ")"

    return new_plan, 0
