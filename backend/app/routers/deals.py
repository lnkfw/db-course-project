from fastapi import APIRouter, Depends

from ..schemas.deal import CancelInput
from ..storage import use_postgres

if use_postgres:
    from ...repositories import trades as deals
else:
    from ..services import deals
from .auth import current_user

router = APIRouter()


@router.post("/ads/{ad_id}/deals", tags=["Сделки"], status_code=201)
def request_deal(ad_id: int, uid: int = Depends(current_user)):
    return deals.request_deal(ad_id, uid)


@router.get("/deals", tags=["Сделки"])
def my_deals(uid: int = Depends(current_user)):
    return deals.my_deals(uid)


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
