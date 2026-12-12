"""
result_maker.py — makes the video preview (card #20) and the final results (cards #21, #22).

It is where the services work together. It calls the image maker, the director
and the file helpers, saves every file in the files table, and adds every real
cost to the order.

    preview = make_preview(session, order, changes=None)          # the first preview
    preview = make_preview(session, order, changes="gold cap")    # after she asked for a change

THE PREVIEW (video only, D46, D65)
  1. upgrade each of her photos      (once: reused by fingerprint after that)
  2. write the plan, or change it    (the director)
  3. write the preview prompt        (the director)
  4. make 1 preview image            (the image maker, in the shape of her place)
She then sees: each photo before and after the upgrade, the plan, and the preview.

THE RESULT (card #21: images; card #22: videos)
    version = make_result(session, order)      # 1, then 2, 3... after each edit
Every version is a new result file. Parts made the same way before (same
fingerprint) are reused, so a text-only edit costs no AI at all.
"""
import shutil
from pathlib import Path

from app import order_flow
from app.config import settings
from app.models import VersionFile
from app.services import (director, files, image_maker, standard_video, text_drawer, video_editor,
                          video_engines)
from app.services.director_shapes import Plan

# The picture shape for each place she can pick (D70).
PLACE_SHAPES = {
    "reel": "9:16",
    "story": "9:16",
    "tiktok": "9:16",
    "facebook_post": "1:1",
    "instagram_post": "4:5",
    "cover": "16:9",
    "meta_ad": "1:1",
    "google_ad": "1:1",
}


# Every video is tall (the video size in settings is 448 × 768).
VIDEO_SHAPE = "9:16"

# Card #35: the first real Pro video showed a hand lifting the bottle cap.
# Card #36: then the bottle turned and its pattern changed; "facing the camera" and
# "exactly the same" were added (the main fix for that is in the workflow: the last
# frame is pinned to the real picture, see video_engines/comfyui.py, END_ZOOM).
# Every shot prompt ends with this sentence, whatever the director wrote.
# It says only what we WANT. "Hands" is in the workflow's "no" list instead
# (workflows/ltx_image_to_video.json, node 4), because a video model often
# misses the word "no" and draws the hands anyway.
STILL_PRODUCT = ("The product stands alone, closed, fixed in place and facing the camera the whole time. "
                 "Its shape, colours and label stay sharp and exactly the same. "
                 "Only the camera and the light move.")


def aspect_for(place):
    """The picture shape for a place. An unknown place gets a square (1:1)."""
    return PLACE_SHAPES.get(place, "1:1")


# --- The preview ------------------------------------------------------------------

def make_preview(session, order, changes=None):
    """Make the preview for a video order. Return the new preview_image row.

    changes is None for the first preview, or her typed change ("use roses instead").
    """
    if not order_flow.is_video(order):
        raise ValueError("Only video orders have a preview (D46).")

    # 1. Upgrade each of her photos (or reuse the upgrades made before).
    order.set_progress("Checking your photos", 10)
    photos = files.photos_for(session, order.id)
    upgrade_photos(session, order)

    # 2. Write the plan, or change it.
    order.set_progress("Planning your video", 40)
    if changes is None or order.plan is None:
        plan, cost = director.write_plan(order, photos)
    else:
        old_plan = Plan.model_validate(order.plan)
        plan, cost = director.apply_changes(order, old_plan, changes, photos)
    order.plan = plan.model_dump()          # a NEW dict, so the database saves it (card #3)
    order.real_cost_usd = order.real_cost_usd + cost

    # 3. Write the prompt for the preview image. It looks at her (upgraded) photos.
    references = files.reference_images(session, order)
    prompt, cost = director.write_image_prompt(order, references, changes)
    order.real_cost_usd = order.real_cost_usd + cost

    # 4. Make the preview image.
    order.set_progress("Making your preview", 70)
    preview = make_preview_image(session, order, prompt, references, changes)

    order.set_progress("Your preview is ready", 100)
    session.add(order)
    session.commit()
    return preview


def upgrade_photos(session, order):
    """Upgrade each of her photos once. If an upgrade made the same way exists, reuse it."""
    for photo in files.photo_rows(session, order.id):
        photo_path = Path(photo.path)
        # The fingerprint: the job, the model, WHICH photo, and what is inside it.
        # photo.id matters: two photos that look the same must each get their own upgrade,
        # or the second photo would "reuse" the first one's and have no upgrade of its own.
        code = files.fingerprint(["upgrade", settings.upgrade_model(), photo.id, photo_path])
        if files.find_reusable(session, order.id, code) is not None:
            continue                         # already upgraded the same way: nothing to do

        out_path = files.order_dir(order.id) / f"upgraded_{photo.id}.png"
        cost = image_maker.upgrade_photo(photo_path, out_path)
        files.add_file(session, order.id, "upgraded_photo", out_path,
                       fingerprint=code, cost_usd=cost, source_id=photo.id)
        order.real_cost_usd = order.real_cost_usd + cost


def make_preview_image(session, order, prompt, references, changes):
    """Make one preview image (or reuse one made the same way). Return its files row."""
    shape = aspect_for(order.place)
    code = files.fingerprint(["preview", settings.IMAGE_MODEL, prompt, shape] + references)

    reusable = files.find_reusable(session, order.id, code)
    if reusable is not None:
        return reusable

    number = len(files.rows_of_kind(session, order.id, "preview_image")) + 1
    out_path = files.order_dir(order.id) / f"preview_{number}.png"
    cost = image_maker.make_image(prompt, references, out_path, aspect_ratio=shape)
    order.real_cost_usd = order.real_cost_usd + cost
    return files.add_file(session, order.id, "preview_image", out_path,
                          fingerprint=code, cost_usd=cost, note=changes)


# --- The final result -------------------------------------------------------------

def make_result(session, order):
    """Make the next version of the result from order.plan. Return the new version number."""
    if order.plan is None:
        raise ValueError("The order has no plan yet. The director writes it first.")

    if order_flow.is_video(order):
        return make_video_result(session, order)
    return make_image_result(session, order)


def make_image_result(session, order):
    """Image and image ad: 1 AI picture (or the reused one), then the text on top for an ad."""
    plan = Plan.model_validate(order.plan)
    version = order.current_version + 1
    folder = files.order_dir(order.id)

    # 1. The AI picture. Reused if it was made the same way before (for example a price-only edit).
    order.set_progress("Making your image", 30)
    picture = make_picture(session, order, plan.pictures[0].prompt, aspect_for(order.place))

    # 2. The result file: the picture with the text on top (ads), or a plain copy.
    order.set_progress("Adding the finishing touches", 80)
    result_path = folder / f"result_v{version}.png"
    if order.output_type == "image_ad" and plan.texts:
        text_drawer.draw_texts(Path(picture.path), plan.texts, result_path)
    else:
        shutil.copy(picture.path, result_path)
    result = files.add_file(session, order.id, "result", result_path)

    # 3. Remember which files this version uses (card #4), and save.
    link_to_version(session, order.id, version, [picture, result])
    order.current_version = version
    order.set_progress("Your image is ready", 100)
    session.add(order)
    session.commit()
    return version


def make_picture(session, order, prompt, shape, kind="scene_image"):
    """One AI picture for the result, or the same one made before.

    kind is "scene_image" (image orders and Standard videos) or "start_image" (Pro shots).

    The fingerprint holds everything that decides how the picture looks: the model,
    the prompt, the shape, and the pictures it looks at. Texts are NOT in it, because
    our code draws them on top later. So a text-only edit reuses this picture.
    """
    references = files.reference_images(session, order)
    code = files.fingerprint(["picture", settings.IMAGE_MODEL, prompt, shape] + references)

    reusable = files.find_reusable(session, order.id, code)
    if reusable is not None:
        return reusable

    number = len(files.rows_of_kind(session, order.id, kind)) + 1
    out_path = files.order_dir(order.id) / f"{kind}_{number}.png"
    cost = image_maker.make_image(prompt, references, out_path, aspect_ratio=shape)
    order.real_cost_usd = order.real_cost_usd + cost
    return files.add_file(session, order.id, kind, out_path, fingerprint=code, cost_usd=cost)


def link_to_version(session, order_id, version, file_rows):
    """Save one version_files row per file: "this version uses this file".

    The same file can appear twice in file_rows (for example 2 shots made exactly the
    same way are 1 reused file). It is linked only once, because the database allows
    each (order, version, file) only once (card #4).
    """
    linked_ids = []
    for row in file_rows:
        if row.id in linked_ids:
            continue
        session.add(VersionFile(order_id=order_id, version=version, file_id=row.id))
        linked_ids.append(row.id)
    session.commit()


# --- The final video (Standard and Pro) ---------------------------------------------

def make_video_result(session, order):
    """Standard or Pro video, then text (ads) and music. Return the new version number.

    Every AI part (picture, shot) is saved with its fingerprint as soon as it is made.
    So if something fails half way, "Try again" reuses the finished parts for free.
    """
    plan = Plan.model_validate(order.plan)
    version = order.current_version + 1
    folder = files.order_dir(order.id)
    moving_path = folder / f"video_v{version}_moving.mp4"

    # 1. The moving video, without text or music.
    if order.quality == "pro":
        seconds, parts = make_pro_video(session, order, plan, moving_path)
    else:
        seconds, parts = make_standard_video(session, order, plan, moving_path)

    # 2. Text on top (ads only), then music.
    order.set_progress("Adding the finishing touches", 90)
    with_text_path = folder / f"video_v{version}_text.mp4"
    if order.output_type == "video_ad" and plan.texts:
        video_editor.add_texts(moving_path, plan.texts, with_text_path)
    else:
        shutil.copy(moving_path, with_text_path)

    result_path = folder / f"result_v{version}.mp4"
    if plan.music:
        video_editor.add_music(with_text_path, seconds, result_path)
    else:
        shutil.copy(with_text_path, result_path)

    # 3. Delete the in-between files. The parts (pictures, shots) stay, for reuse.
    moving_path.unlink()
    with_text_path.unlink()

    # 4. Save the result, link everything this version uses, and save the order.
    result = files.add_file(session, order.id, "result", result_path)
    link_to_version(session, order.id, version, parts + [result])
    order.current_version = version
    order.set_progress("Your video is ready", 100)
    session.add(order)
    session.commit()
    return version


def make_standard_video(session, order, plan, out_path):
    """Standard: 1 AI picture per scene (or the same one made before), then FFmpeg moves them.
    Return (seconds, the scene picture rows)."""
    seconds_each = scene_seconds(plan, order)
    rows = []
    paths = []
    effects = []
    number = 1
    for picture in plan.pictures:
        order.set_progress(f"Making scene {number} of {len(plan.pictures)}", 20 + 50 * number // len(plan.pictures))
        row = make_picture(session, order, picture.prompt, VIDEO_SHAPE, "scene_image")
        rows.append(row)
        paths.append(Path(row.path))
        effects.append(picture.effect)
        number = number + 1

    order.set_progress("Moving the scenes", 80)
    seconds = standard_video.animate(paths, seconds_each, effects, out_path)
    return seconds, rows


def scene_seconds(plan, order):
    """How long each scene is shown. From the plan; if the plan has no seconds, share the length equally."""
    seconds = []
    for picture in plan.pictures:
        seconds.append(picture.seconds)

    if 0 in seconds:
        share = order.length_seconds / len(plan.pictures)
        seconds = []
        for picture in plan.pictures:
            seconds.append(share)
    return seconds


def make_pro_video(session, order, plan, out_path):
    """Pro: 1 start picture per shot, then the video engine makes each shot move.
    Shots made the same way before are reused. Return (seconds, the picture and shot rows)."""
    seed = order_seed(order)
    engine = video_engines.get_engine(settings.VIDEO_ENGINE)

    def report(text, progress):
        """The engine tells us how far it is; we show it to her."""
        order.set_progress(text, progress)

    # 1. The start pictures, by their id in the plan ("p1", "p2"...).
    start_rows = {}
    for picture in plan.pictures:
        start_rows[picture.id] = make_picture(session, order, picture.prompt, VIDEO_SHAPE, "start_image")

    # 2. One shot per plan shot. Each finished shot is saved at once, so a retry reuses it.
    shot_rows = []
    shot_paths = []
    seconds = 0
    for shot in plan.shots:
        start_path = Path(start_rows[shot.picture_id].path)
        code = files.fingerprint(["shot", settings.VIDEO_ENGINE, shot.video_prompt, shot.seconds,
                                  seed, start_path])
        row = files.find_reusable(session, order.id, code)
        if row is None:
            number = len(files.rows_of_kind(session, order.id, "shot")) + 1
            shot_path = files.order_dir(order.id) / f"shot_{number}.mp4"
            prompt = shot.video_prompt.strip() + " " + STILL_PRODUCT
            cost = engine.make_shot(start_path, prompt, shot.seconds, seed, shot_path, report)
            order.real_cost_usd = order.real_cost_usd + cost
            row = files.add_file(session, order.id, "shot", shot_path, fingerprint=code, cost_usd=cost)
        shot_rows.append(row)
        shot_paths.append(Path(row.path))
        seconds = seconds + shot.seconds

    # 3. Join the shots with a hard cut, so no time is lost.
    order.set_progress("Joining the shots", 85)
    video_editor.join_without_fades(shot_paths, out_path)
    return seconds, list(start_rows.values()) + shot_rows


def order_seed(order):
    """A fixed number for the AI, made from the order id. The same order always gets the same
    seed, so its fingerprints stay the same and finished shots can be reused."""
    return int(order.id, 16) % 1_000_000
