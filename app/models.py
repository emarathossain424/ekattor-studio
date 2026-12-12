"""
models.py — the database tables.

Each class with table=True is ONE table. Each field is ONE column.
The same class is also a normal Python class, so you can write:

    order = Order(output_type="image", category="perfume", place="facebook_post")
    order.status        # "asking"

The full meaning of every field is in the design doc, section 7.1.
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
