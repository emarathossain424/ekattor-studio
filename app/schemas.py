"""
schemas.py — the SHAPES of what the API sends to React, and what React sends (card #27).

FastAPI uses these Pydantic classes to:
  1. check and clean every answer before it is sent,
  2. draw the /docs page, so React knows exactly what to expect.

    order_out(session, order)  →  OrderOut   (everything React needs to show one order)
    CampaignOut                             (every item of a Campaign, card #33)

An example OrderOut is in the design doc, section 8.1.
"""
from pathlib import Path

from pydantic import BaseModel
from sqlmodel import select

from app.models import VersionFile
from app.services import files


class PhotoOut(BaseModel):
    """One of her photos, and its upgraded copy (video only, D65)."""
    id: int
    url: str                            # her photo
    upgraded_url: str | None            # the upgraded copy, or None (images, or not made yet)
    use_original: bool                  # she tapped "Use my original"


class ResultOut(BaseModel):
    """One finished version she can download."""
    version: int                        # 1, 2, 3...
    url: str


class OrderOut(BaseModel):
    """Everything React needs to draw the screen for one order."""
    id: str
    campaign_id: str | None             # Campaign only (card #33): the lead order's id. Else None.
    output_type: str
    place: str
    quality: str | None
    length_seconds: int | None
    product_name: str | None

    # Where the order is now
    status: str                         # see app/order_flow.py
    busy: bool                          # True: show the progress bar, disable the buttons
    step_text: str                      # "Making your preview"
    progress: int                       # 0 to 100
    error: str | None                   # a simple message, or None

    # Money (D68, D69)
    total_credits: int                  # the price she saw once
    paid_credits: int                   # taken so far

    # Questions, plan, pictures, results
    questions: list                     # the director's questions (shape: director_shapes.Question)
    answers: dict
    plan_text: str | None               # the plan in plain words (video preview screen)
    photos: list[PhotoOut]
    preview_image_url: str | None       # the newest preview (video only)
    results: list[ResultOut]


class CampaignOut(BaseModel):
    """Every item of a Campaign in one answer (card #33). React asks this every 2 seconds.

    The questions, answers and preview are on the LEAD order (items[0]).
    Use the lead's id for /answers, /photos and /preview.
    """
    campaign_id: str
    lead_id: str
    status: str                         # one status for the set (campaign.campaign_status)
    total_credits: int                  # the price she saw once, for the whole set
    paid_credits: int                   # taken so far, for the whole set
    items: list[OrderOut]               # the lead first, then the other places


# --- What React sends (card #27) ---------------------------------------------------

class AnswersIn(BaseModel):
    """Her answers: question id → answer. A missing answer takes the question's default."""
    answers: dict[str, str | list[str] | bool]


class PreviewIn(BaseModel):
    """Her decision on the video preview (D46, D65).

    {"ok": true}                                  "Yes, make the video"
    {"ok": false, "changes": "use roses instead"}  a change (costs extra)
    use_original: the ids of the photos where she tapped "Use my original"
    """
    ok: bool
    changes: str | None = None
    use_original: list[int] = []


class EditIn(BaseModel):
    """A change to the finished result, in her own words (D45). Costs extra."""
    changes: str


def order_out(session, order):
    """Build the OrderOut for one order, from the order row and its files."""
    plan_text = None
    if order.plan:
        plan_text = order.plan.get("plan_text")

    return OrderOut(
        id=order.id,
        campaign_id=order.campaign_id,
        output_type=order.output_type,
        place=order.place,
        quality=order.quality,
        length_seconds=order.length_seconds,
        product_name=order.product_name,
        status=order.status,
        busy=order.busy,
        step_text=order.step_text,
        progress=order.progress,
        error=order.error,
        total_credits=order.total_credits,
        paid_credits=order.paid_credits,
        questions=order.questions,
        answers=order.answers,
        plan_text=plan_text,
        photos=photos_out(session, order),
        preview_image_url=newest_preview_url(session, order),
        results=results_out(session, order),
    )


def photos_out(session, order):
    """Each of her photos with its upgraded copy, if there is one."""
    photos = []
    for photo in files.photo_rows(session, order.id):
        upgraded = files.upgraded_copy_of(session, photo)
        upgraded_url = None
        use_original = False
        if upgraded is not None:
            upgraded_url = files.public_url(Path(upgraded.path))
            use_original = upgraded.use_original
        photos.append(PhotoOut(id=photo.id, url=files.public_url(Path(photo.path)),
                               upgraded_url=upgraded_url, use_original=use_original))
    return photos


def newest_preview_url(session, order):
    """The address of the newest preview image, or None."""
    previews = files.rows_of_kind(session, order.id, "preview_image")
    if not previews:
        return None
    newest = previews[-1]                       # rows_of_kind gives the oldest first
    return files.public_url(Path(newest.path))


def results_out(session, order):
    """Every finished version, oldest first, with its version number from version_files."""
    results = []
    for row in files.rows_of_kind(session, order.id, "result"):
        query = select(VersionFile).where(VersionFile.file_id == row.id)
        link = session.exec(query).first()
        if link is not None:
            results.append(ResultOut(version=link.version, url=files.public_url(Path(row.path))))
    return results
