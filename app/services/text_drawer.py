"""
text_drawer.py — draws text (name, price, offer) on pictures. No AI here (D42).

The AI never paints text, because it breaks Bangla letters and can get the price
wrong. Our code draws it instead, on a see-through layer on top of the picture.

    draw_texts(picture_path, plan.texts, out_path)    # all text lines on one picture
    text_layer("ঈদ অফার", "bottom", 56, 448, 768)     # one text line, see-through around it

BANGLA NEEDS "SHAPING"
Bangla letters join and change shape (ক + ্ + ষ = ক্ষ, and ি is drawn BEFORE
its letter). Pillow does this only with its "raqm" layout. On this Mac, raqm
needs to find the libfribidi library from Homebrew, so start Python with:

    DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib

If shaping is missing, Bangla text stops with a TextDrawError. We never draw
broken Bangla quietly.
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from app.config import settings

# The colours of the text (gold), its shadow, and the soft band behind it.
TEXT_COLOUR = (246, 226, 180, 255)
SHADOW_COLOUR = (0, 0, 0, 220)
BAND_COLOUR = (0, 0, 0, 150)

# How high the text sits, as a part of the picture height (0 = top, 1 = bottom).
TOP_POSITION = 0.08
BOTTOM_POSITION = 0.80

# The text may use at most 90% of the picture width.
MAX_TEXT_WIDTH = 0.90

# The first and last letters of the Bangla block in Unicode.
BANGLA_FIRST = "ঀ"     # ঀ
BANGLA_LAST = "৿"


class TextDrawError(Exception):
    """The text cannot be drawn correctly (for example: Bangla without shaping)."""


def is_bangla(text):
    """True if the text has at least one Bangla letter (৳ counts too)."""
    for letter in text:
        if BANGLA_FIRST <= letter <= BANGLA_LAST:
            return True
    return False


def bangla_shaping_works():
    """True if Pillow can join Bangla letters correctly (its raqm layout is available)."""
    return features.check("raqm")


def load_font(text, size):
    """The right font for this text: Bangla or English."""
    if not is_bangla(text):
        return ImageFont.truetype(settings.FONT_ENGLISH, size)

    if not bangla_shaping_works():
        raise TextDrawError(
            "Bangla text needs shaping (Pillow raqm), or the letters break. "
            "Start the program with DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib "
            "(see docs/learning/task-13-text-drawer.md)."
        )
    return ImageFont.truetype(settings.FONT_BANGLA, size, layout_engine=ImageFont.Layout.RAQM)


def fit_font_size(text, size, width):
    """Make the font smaller until the text fits in 90% of the picture width."""
    max_width = width * MAX_TEXT_WIDTH
    while size > 12:
        font = load_font(text, size)
        if font.getlength(text) <= max_width:
            return size
        size = size - 4
    return size


def text_layer(text, place, size, width, height):
    """One line of text on a see-through layer of the picture's size.

    place is "top", "center" or "bottom". The text is centred left to right,
    gold, with a soft shadow and a soft dark band behind it, so it is easy to
    read on any background.
    """
    size = fit_font_size(text, size, width)
    font = load_font(text, size)

    # Where the text starts: x centres it, y comes from the place.
    x = (width - font.getlength(text)) / 2
    if place == "top":
        y = height * TOP_POSITION
    elif place == "center":
        y = (height - size) / 2
    else:
        y = height * BOTTOM_POSITION

    layer = Image.new("RGBA", (width, height))           # fully see-through to start

    # 1. A soft dark band behind the text.
    band = Image.new("RGBA", (width, height))
    ImageDraw.Draw(band).rectangle([0, y - size * 0.6, width, y + size * 1.7], fill=BAND_COLOUR)
    band = band.filter(ImageFilter.GaussianBlur(size * 0.5))
    layer = Image.alpha_composite(layer, band)

    # 2. A soft shadow, 2 pixels lower.
    shadow = Image.new("RGBA", (width, height))
    ImageDraw.Draw(shadow).text((x, y + 2), text, font=font, fill=SHADOW_COLOUR)
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))
    layer = Image.alpha_composite(layer, shadow)

    # 3. The text itself.
    ImageDraw.Draw(layer).text((x, y), text, font=font, fill=TEXT_COLOUR)
    return layer


def draw_texts(picture_path, texts, out_path):
    """Draw every text line (from plan.texts) on the picture. Save as PNG. Return out_path."""
    picture = Image.open(picture_path).convert("RGBA")

    for text_item in texts:
        layer = text_layer(text_item.text, text_item.place, text_item.size, picture.width, picture.height)
        picture = Image.alpha_composite(picture, layer)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    picture.convert("RGB").save(out_path, "PNG")
    return out_path
