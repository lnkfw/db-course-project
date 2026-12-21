from fastapi import HTTPException

from ...repositories.ads import get_by_id
from ..schemas.ad import AdResponse
from ..storage import profiles, users


def find_ad(ad_id: int) -> AdResponse:
    ad = get_by_id(ad_id)
    if ad is None:
        raise HTTPException(404, "Объявление не найдено")
    return ad


def available_ad(ad_id: int, uid: int) -> AdResponse:
    ad = find_ad(ad_id)
    if ad.status != "active" or not users[ad.seller_id].is_active:
        raise HTTPException(404, "Объявление недоступно")
    if ad.seller_id == uid:
        raise HTTPException(403, "Это ваше объявление")
    return ad


def describe_with_partner(item, uid):
    other = item["seller_id"] if uid == item["buyer_id"] else item["buyer_id"]
    return dict(item, title=find_ad(item["ad_id"]).title,
                partner_id=other, partner=profiles[other].display_name)
