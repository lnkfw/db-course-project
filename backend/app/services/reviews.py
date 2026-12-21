from fastapi import HTTPException

from ..schemas.review import ReviewInput
from ..storage import deals, reviews, users
from .common import now
from .deals import private_deal


def received(user_id: int):
    if user_id not in users or not users[user_id].is_active:
        raise HTTPException(404, "Пользователь не найден")
    items = []
    for (did, author), entry in reviews.items():
        deal = deals[did]
        target = deal["buyer_id"] if author == deal["seller_id"] else deal["seller_id"]
        if target == user_id:
            items.append(entry)
    return items


def review(deal_id: int, data: ReviewInput, uid: int):
    deal = private_deal(deal_id, uid)
    if deal["status"] != "completed":
        raise HTTPException(409, "Дождитесь завершения сделки")
    if (deal_id, uid) in reviews:
        raise HTTPException(409, "Вы уже оставили отзыв")
    entry = dict(deal_id=deal_id, author_id=uid, created_at=now(), **data.model_dump())
    reviews[deal_id, uid] = entry
    return entry
