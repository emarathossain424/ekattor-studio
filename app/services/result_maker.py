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
from app.services import director, files, image_maker, text_drawer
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
        raise NotImplementedError("Video results are built in card #22.")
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


def make_picture(session, order, prompt, shape):
    """One AI picture for the result (kind "scene_image"), or the same one made before.

    The fingerprint holds everything that decides how the picture looks: the model,
    the prompt, the shape, and the pictures it looks at. Texts are NOT in it, because
    our code draws them on top later. So a text-only edit reuses this picture.
    """
    references = files.reference_images(session, order)
    code = files.fingerprint(["picture", settings.IMAGE_MODEL, prompt, shape] + references)

    reusable = files.find_reusable(session, order.id, code)
    if reusable is not None:
        return reusable

    number = len(files.rows_of_kind(session, order.id, "scene_image")) + 1
    out_path = files.order_dir(order.id) / f"picture_{number}.png"
    cost = image_maker.make_image(prompt, references, out_path, aspect_ratio=shape)
    order.real_cost_usd = order.real_cost_usd + cost
    return files.add_file(session, order.id, "scene_image", out_path, fingerprint=code, cost_usd=cost)


def link_to_version(session, order_id, version, file_rows):
    """Save one version_files row per file: "this version uses this file"."""
    for row in file_rows:
        session.add(VersionFile(order_id=order_id, version=version, file_id=row.id))
    session.commit()
