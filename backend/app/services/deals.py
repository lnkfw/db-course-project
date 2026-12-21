from fastapi import HTTPException

from ..schemas.ad import AdResponse
from ..schemas.deal import CancelInput
from ..storage import deal_ids, deals, reviews
from .ads import available_ad, describe_with_partner, find_ad
from .common import now


def private_deal(deal_id: int, uid: int):
    deal = deals.get(deal_id)
    if not deal or uid not in (deal["buyer_id"], deal["seller_id"]):
        raise HTTPException(404, "Сделка не найдена")
    return deal


def set_status(ad: AdResponse, status: str):
    ad.status = status
    ad.updated_at = now()


def request_deal(ad_id: int, uid: int):
    ad = available_ad(ad_id, uid)
    if any(d["ad_id"] == ad_id and d["status"] in ("pending", "accepted")
           for d in deals.values()):
        raise HTTPException(409, "Уже есть заявка")
    did = next(deal_ids)
    deals[did] = dict(deal_id=did, ad_id=ad_id, buyer_id=uid,
                      seller_id=ad.seller_id, deal_price=ad.price,
                      status="pending", created_at=now(),
                      buyer_confirmed_at=None, seller_confirmed_at=None)
    set_status(ad, "reserved")
    return deals[did]


def my_deals(uid: int):
    return [
        dict(describe_with_partner(d, uid), reviewed=(d["deal_id"], uid) in reviews)
        for d in reversed(deals.values()) if uid in (d["buyer_id"], d["seller_id"])
    ]


def accept(deal_id: int, uid: int):
    deal = private_deal(deal_id, uid)
    if uid != deal["seller_id"]:
        raise HTTPException(403, "Принять заявку может только продавец")
    if deal["status"] != "pending":
        raise HTTPException(409, "Заявка уже обработана")
    deal.update(status="accepted", accepted_at=now())
    return deal


def cancel(deal_id: int, data: CancelInput | None, uid: int):
    deal = private_deal(deal_id, uid)
    if deal["status"] not in ("pending", "accepted"):
        raise HTTPException(409, "Сделка уже закрыта")
    ad = find_ad(deal["ad_id"])
    deal.update(status="cancelled", cancelled_at=now(),
                cancelled_by_user_id=uid, cancel_reason=data.reason if data else None)
    set_status(ad, "active")
    return deal


def confirm(deal_id: int, uid: int):
    deal = private_deal(deal_id, uid)
    key = "buyer_confirmed_at" if uid == deal["buyer_id"] else "seller_confirmed_at"
    if deal["status"] != "accepted" or deal[key] is not None:
        raise HTTPException(409, "Подтверждение недоступно")
    ad = find_ad(deal["ad_id"])
    deal[key] = now()
    if deal["buyer_confirmed_at"] and deal["seller_confirmed_at"]:
        deal.update(status="completed", completed_at=now())
        set_status(ad, "sold")
    return deal
