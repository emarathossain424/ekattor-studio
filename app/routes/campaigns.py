"""
campaigns.py — the Campaign view (card #33).

    GET /api/campaigns/{campaign_id}     every item of a Campaign, in one answer

React asks this every 2 seconds while a Campaign is being made, instead of asking
for each order. The campaign id is the lead order's id (see app/services/campaign.py).
A new Campaign is made with POST /api/orders and tool "campaign" (routes/orders.py).
"""
from fastapi import APIRouter, Depends, HTTPException

from app.db import get_session
from app.schemas import CampaignOut, order_out
from app.services import campaign

router = APIRouter(prefix="/api")


@router.get("/campaigns/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: str, session=Depends(get_session)):
    """Every item of the Campaign, the lead first, with the totals for the whole set."""
    orders = campaign.orders_of(session, campaign_id)
    if len(orders) == 0:
        raise HTTPException(status_code=404, detail="Campaign not found")

    total_credits = 0
    paid_credits = 0
    items = []
    for order in orders:
        total_credits = total_credits + order.total_credits
        paid_credits = paid_credits + order.paid_credits
        items.append(order_out(session, order))

    return CampaignOut(
        campaign_id=campaign_id,
        lead_id=orders[0].id,
        status=campaign.campaign_status(orders),
        total_credits=total_credits,
        paid_credits=paid_credits,
        items=items,
    )
