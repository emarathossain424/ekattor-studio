"""
files.py — helpers for the files of an order: save, fingerprint, reuse.

Every photo and result is a file on disk AND a row in the "files" table (card #4).
These helpers keep the two together.

    folder = order_dir("a1b2c3d4")                   # storage/orders/a1b2c3d4/
    code   = fingerprint([prompt, seconds, effect])  # how a file was made, as a short code
    old    = find_reusable(session, order_id, code)  # made the same way before? reuse it!
    row    = add_file(session, order_id, "scene_image", path, fingerprint=code, cost_usd=0.014)
    refs   = reference_images(session, order)        # the pictures the image model must look at
    url    = public_url(path)                        # "/files/orders/a1b2c3d4/scene_1.png"

THE MONEY-SAVING IDEA
Before making a picture, we make its fingerprint: a short code of everything that
decides how it looks (prompt, seconds, effect, the photos it starts from). If a
file with the same code already exists for this order, we use it again for free.
"""
import hashlib
from pathlib import Path

from sqlmodel import select

from app.config import settings
from app.models import File

# A fingerprint is the first 16 letters of a SHA-256 code. That is enough to be unique here.
FINGERPRINT_LENGTH = 16


def order_dir(order_id):
    """The folder for one order's files. Made if it does not exist yet."""
    folder = settings.STORAGE_DIR / "orders" / order_id
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def public_url(path):
    """The web address React uses to show a file.

    storage/orders/a1b2c3d4/preview_1.png  →  /files/orders/a1b2c3d4/preview_1.png
    """
    inside_storage = Path(path).relative_to(settings.STORAGE_DIR)
    return "/files/" + inside_storage.as_posix()


# --- Fingerprint -------------------------------------------------------------

def fingerprint(parts):
    """A short code (16 letters) made from a list of parts.

    Same parts → same code. One part different → a different code.
    A part that is a file Path counts by what is INSIDE the file, not its name,
    so a changed picture gives a new code even if its name is the same.
    """
    pieces = []
    for part in parts:
        if isinstance(part, Path):
            pieces.append(file_content_code(part))
        else:
            pieces.append(str(part))

    joined = "|".join(pieces)
    full_code = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return full_code[:FINGERPRINT_LENGTH]


def file_content_code(path):
    """A SHA-256 code of everything inside a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- Saving and finding files --------------------------------------------------

def add_file(session, order_id, kind, path, fingerprint=None, cost_usd=0, note=None, source_id=None):
    """Save one row in the files table for a file that is already on disk. Return the row."""
    row = File(order_id=order_id, kind=kind, path=str(path), fingerprint=fingerprint,
               cost_usd=cost_usd, note=note, source_id=source_id)
    session.add(row)
    session.commit()
    session.refresh(row)          # read it back, so row.id has the number the database gave
    return row


def find_reusable(session, order_id, code):
    """A file of this order made with the same fingerprint, still on disk. Or None."""
    query = select(File).where(File.order_id == order_id).where(File.fingerprint == code)
    rows = session.exec(query).all()
    for row in rows:
        if Path(row.path).exists():
            return row
    return None


def rows_of_kind(session, order_id, kind):
    """All files of one kind for this order (for example "preview_image"), oldest first."""
    query = select(File).where(File.order_id == order_id).where(File.kind == kind).order_by(File.id)
    return session.exec(query).all()


def photo_rows(session, order_id):
    """Her photos (kind "photo") as rows of the files table, first one first."""
    return rows_of_kind(session, order_id, "photo")


def photos_for(session, order_id):
    """Her photos (kind "photo"), first one first, as Paths."""
    paths = []
    for row in photo_rows(session, order_id):
        paths.append(Path(row.path))
    return paths


# --- The pictures the image model must look at (spec 9.2, D65) -----------------

def reference_images(session, order):
    """The pictures to send with every new picture of this order, in this order:

    1. the approved preview image, if there is one (video, after she said "yes").
       A Campaign item uses the LEAD order's approved preview, so every item of the
       set looks the same (card #33);
    2. each of her photos: its upgraded copy, or her original photo when she
       tapped "Use my original" (or when there is no upgraded copy, like in images).
    """
    references = []

    preview = approved_preview(session, order.id)
    if preview is None and order.campaign_id is not None:
        preview = approved_preview(session, order.campaign_id)     # the lead's id = the campaign id
    if preview is not None:
        references.append(Path(preview.path))

    for photo in photo_rows(session, order.id):
        upgraded = upgraded_copy_of(session, photo)
        if upgraded is None or upgraded.use_original:
            references.append(Path(photo.path))
        else:
            references.append(Path(upgraded.path))

    return references


def approved_preview(session, order_id):
    """The newest preview image she approved, or None."""
    query = (select(File)
             .where(File.order_id == order_id)
             .where(File.kind == "preview_image")
             .where(File.approved == True)  # noqa: E712  (SQL needs "== True", not "is True")
             .order_by(File.id.desc()))
    return session.exec(query).first()


def upgraded_copy_of(session, photo):
    """The newest upgraded copy of one of her photos, or None."""
    query = (select(File)
             .where(File.kind == "upgraded_photo")
             .where(File.source_id == photo.id)
             .order_by(File.id.desc()))
    return session.exec(query).first()
