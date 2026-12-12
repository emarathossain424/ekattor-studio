"""
image_maker.py — makes pictures, and upgrades her photo.

Two jobs:

    cost = make_image(prompt, references, out_path, aspect_ratio="9:16")
        A new picture: the final image, the video preview, or a scene picture.

    cost = upgrade_photo(photo, out_path)
        Her photo, cleaned and sharpened, with the product kept exactly the same (D47).

Which engine runs is a setting:
    IMAGE_ENGINE=fake        → no AI, cost 0. make_image resizes her photo,
                               upgrade_photo copies it. (The default.)
    IMAGE_ENGINE=openrouter  → the real image model:
                               make_image uses IMAGE_MODEL + IMAGE_API,
                               upgrade_photo uses settings.upgrade_model() + upgrade_api().

No model name is written here. They all come from settings (D74).
"""
from PIL import Image, ImageOps

from app.config import PROMPTS_DIR, settings
from app.services import openrouter

# The size (width, height) of a FAKE picture for each shape.
# 9:16 is the video size from the settings, so a fake preview matches a real video.
FAKE_SIZES = {
    "9:16": (settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT),    # tall: Reel, Story
    "1:1": (768, 768),                                        # square: Facebook post
    "4:5": (640, 800),                                        # a bit tall: Instagram post
    "16:9": (768, 432),                                       # wide: cover photo
}

# The colour of a fake picture when there is no photo to start from.
FAKE_GREY = (200, 200, 200)


def make_image(prompt, references, out_path, aspect_ratio="9:16"):
    """Make one picture and save it to out_path as PNG. Return the cost in $."""
    if settings.IMAGE_ENGINE == "fake":
        return make_fake_image(references, out_path, aspect_ratio)

    if settings.IMAGE_ENGINE == "openrouter":
        return openrouter.make_image(
            model=settings.IMAGE_MODEL,
            api=settings.IMAGE_API,
            prompt=prompt,
            references=references,
            out_path=out_path,
            aspect_ratio=aspect_ratio,
        )

    raise ValueError(f'IMAGE_ENGINE must be "fake" or "openrouter", not "{settings.IMAGE_ENGINE}".')


def upgrade_photo(photo, out_path):
    """Clean and sharpen her photo. Save it to out_path as PNG. Return the cost in $."""
    if settings.IMAGE_ENGINE == "fake":
        return copy_as_png(photo, out_path)

    if settings.IMAGE_ENGINE == "openrouter":
        prompt = (PROMPTS_DIR / "upgrade_photo.txt").read_text()
        return openrouter.make_image(
            model=settings.upgrade_model(),
            api=settings.upgrade_api(),
            prompt=prompt,
            references=[photo],
            out_path=out_path,
            aspect_ratio=None,              # keep the shape of her photo
        )

    raise ValueError(f'IMAGE_ENGINE must be "fake" or "openrouter", not "{settings.IMAGE_ENGINE}".')


# --- The fake engine ---------------------------------------------------------

def make_fake_image(references, out_path, aspect_ratio):
    """A free picture of the right size: her first photo, cut to the shape.
    No photo → a plain grey picture. Cost 0."""
    size = FAKE_SIZES.get(aspect_ratio, FAKE_SIZES["9:16"])     # unknown shape → tall

    if references:
        photo = Image.open(references[0]).convert("RGB")
        # ImageOps.fit: make it exactly this size by scaling, then cutting the extra edges.
        # (Stretching would make a round bottle look fat or thin.)
        picture = ImageOps.fit(photo, size)
    else:
        picture = Image.new("RGB", size, FAKE_GREY)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    picture.save(out_path, "PNG")
    return 0


def copy_as_png(photo, out_path):
    """Save the photo again as PNG, unchanged. Cost 0."""
    picture = Image.open(photo).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    picture.save(out_path, "PNG")
    return 0
