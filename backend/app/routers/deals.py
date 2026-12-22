from typing import Literal

from fastapi import APIRouter, Depends, Response

from ..schemas.deal import CancelInput
from ...repositories import trades as deals
from .auth import current_user
from .pagination import pagination

router = APIRouter()


@router.post("/ads/{ad_id}/deals", tags=["Сделки"], status_code=201)
def request_deal(ad_id: int, uid: int = Depends(current_user)):
    return deals.request_deal(ad_id, uid)


@router.get("/deals", tags=["Сделки"])
def my_deals(
    response: Response,
    uid: int = Depends(current_user),
    paging=Depends(pagination),
    sort: Literal["oldest", "newest"] = "newest",
    status: Literal["pending", "accepted", "completed", "cancelled"] | None = None,
):
    """Без page и limit возвращается весь список. X-Total-Count содержит размер выборки."""
    items, total = deals.my_deals(uid, paging, sort, status)
    response.headers["X-Total-Count"] = str(total)
    return items


@router.patch("/deals/{deal_id}/accept", tags=["Сделки"])
def accept(deal_id: int, uid: int = Depends(current_user)):
    return deals.accept(deal_id, uid)


@router.patch("/deals/{deal_id}/cancel", tags=["Сделки"])
def cancel(deal_id: int, data: CancelInput | None = None,
                 uid: int = Depends(current_user)):
    return deals.cancel(deal_id, data, uid)


@router.patch("/deals/{deal_id}/confirm", tags=["Сделки"])
def confirm(deal_id: int, uid: int = Depends(current_user)):
    return deals.confirm(deal_id, uid)
