"""
models.py — the database tables.

Each class with table=True is ONE table. Each field is ONE column.
The same class is also a normal Python class, so you can write:

    order = Order(output_type="image", category="perfume", place="facebook_post")
    order.status        # "asking"

There are 3 tables:
    Order        one customer order               (table "orders")
    File         one photo or result file         (table "files")
    VersionFile  which files each version uses    (table "version_files")

The full meaning of every field is in the design doc, sections 7.1 and 7.2.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def new_id():
    """A short random id, like 'a1b2c3d4'."""
    return uuid.uuid4().hex[:8]


def now():
    """The time now, in UTC (the same everywhere in the world)."""
    return datetime.now(timezone.utc)


class Order(SQLModel, table=True):
    """One customer order: from the first photo to the last version."""

    __tablename__ = "orders"             # the table's name in the database

    # --- Who and what -----------------------------------------------
    id: str = Field(default_factory=new_id, primary_key=True)
    owner_id: str | None = None          # for login later; empty for now
    output_type: str                     # "image", "image_ad", "video", "video_ad"
    campaign_id: str | None = None       # same value for every order of one Campaign (D38)

    # --- What the customer gave on the upload screen (D72) ----------
    product_name: str | None = None      # optional, for example "Rose Attar"
    description: str | None = None       # optional "Product description": price, size, offer...
    category: str                        # from her shop, for example "perfume"
    occasion: str = "regular"            # "regular" or a festival. Always "regular" for now (D73)
    place: str                           # where she will use it, for example "reel" (D70)
    quality: str | None = None           # "standard" or "pro" (videos only)
    length_seconds: int | None = None    # 5, 8 or 10 (videos only, D67)

    # Her typed change that is waiting to be done ("use roses instead", "make the price
    # bigger"). The API saves it; the job reads it and clears it when it is done.
    # Because it is on the order, "Try again" after a failure still knows the change (card #24).
    pending_changes: str | None = None

    # --- Where the order is now -------------------------------------
    status: str = "asking"               # see app/order_flow.py (card #5)
    busy: bool = False                   # True while a worker is working on it
    step_text: str = ""                  # simple words for the customer
    progress: int = 0                    # 0 to 100, for the progress bar
    error: str | None = None             # simple error message, if the last work failed

    # --- What the director and the customer said (JSON columns) -----
    # A JSONB column holds a whole list or dict (JSONB = PostgreSQL's JSON type).
    # default_factory gives every order its OWN new empty list/dict
    # (never one list shared by all orders).
    questions: list = Field(default_factory=list, sa_column=Column(JSONB))
    answers: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    plan: dict | None = Field(default=None, sa_column=Column(JSONB))

    # --- Results and money --------------------------------------------
    current_version: int = 0             # 0 = no result yet
    total_credits: int = 0               # the full price, shown once on the upload screen (D68)
    paid_credits: int = 0                # credits counted so far: Next, preview, Generate, changes
    real_cost_usd: float = 0             # what OpenRouter (and later fal.ai) really charged

    # --- Times ------------------------------------------------------
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)

    def set_progress(self, step_text, progress):
        """Show the customer what is happening now. Example: ("Making your image", 40)."""
        self.step_text = step_text
        self.progress = progress
        self.updated_at = now()


class File(SQLModel, table=True):
    """One file of an order: her photo, an upgraded photo, a preview, a scene,
    a shot, or a finished result. The file itself is on disk; this row says
    where it is and how it was made."""

    __tablename__ = "files"

    # id is a number the database gives: 1, 2, 3...
    # (None at first, then filled in when the row is saved.)
    id: int | None = Field(default=None, primary_key=True)

    # A foreign key: order_id must be the id of a row in the "orders" table.
    # index=True makes "all files of this order" fast to find.
    order_id: str = Field(foreign_key="orders.id", index=True)

    # What kind of file this is:
    #   "photo"          her photo
    #   "upgraded_photo" her photo, cleaned and sharpened by AI (video only)
    #   "preview_image"  the preview she checks before Generate (video only)
    #   "scene_image"    a scene picture for a Standard video
    #   "start_image"    the first picture of a Pro video shot
    #   "shot"           one short video clip
    #   "result"         the finished image or video
    kind: str
    path: str                            # where the file is, for example "storage/orders/a1b2c3d4/photo_1.png"

    approved: bool = False               # True for the preview image she said "yes" to
    use_original: bool = False           # for "upgraded_photo": True when she tapped "Use my original" (D65)

    # For "upgraded_photo": the id of the "photo" it was made from.
    # Another foreign key, this time to the same "files" table.
    source_id: int | None = Field(default=None, foreign_key="files.id")

    note: str | None = None              # for example the change text that made this file
    # A short code made from HOW the file was made (prompt, seconds, seed, picture).
    # Same fingerprint = same file, so we can reuse it instead of paying again (card #14).
    fingerprint: str | None = Field(default=None, index=True)
    cost_usd: float = 0                  # what it really cost to make this file


class VersionFile(SQLModel, table=True):
    """Which files one result version uses. One row = one link.

    Example: version 1 and version 2 both use shot file 7 (only the text changed):
        order_id   version  file_id
        a1b2c3d4   1        7
        a1b2c3d4   2        7
    The shot is saved once, but linked twice.
    """

    __tablename__ = "version_files"

    # The 3 fields TOGETHER are the primary key, so the same link cannot be saved twice.
    order_id: str = Field(foreign_key="orders.id", primary_key=True)
    version: int = Field(primary_key=True)
    file_id: int = Field(foreign_key="files.id", primary_key=True)
