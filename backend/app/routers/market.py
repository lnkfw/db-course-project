from datetime import datetime, timezone
from itertools import count

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from ..storage import ads, users, profiles
from ..schemas.ad import AdResponse
from .auth import current_user

router = APIRouter()
favorites: dict[tuple[int, int], None] = {}


def find_ad(ad_id: int) -> AdResponse:
    for ad in ads:
        if ad.ad_id == ad_id:
            return ad
    raise HTTPException(404, "Объявление не найдено")


def available_ad(ad_id: int, uid: int) -> AdResponse:
    ad = find_ad(ad_id)
    if ad.status != "active" or not users[ad.seller_id].is_active:
        raise HTTPException(404, "Объявление недоступно")
    if ad.seller_id == uid:
        raise HTTPException(403, "Это ваше объявление")
    return ad


@router.put("/favorites/{ad_id}", tags=["Избранное"], status_code=204)
async def add_favorite(ad_id: int, uid: int = Depends(current_user)):
    available_ad(ad_id, uid)
    favorites[uid, ad_id] = None


@router.delete("/favorites/{ad_id}", tags=["Избранное"], status_code=204)
async def remove_favorite(ad_id: int, uid: int = Depends(current_user)):
    favorites.pop((uid, ad_id), None)


@router.get("/favorites/ids", tags=["Избранное"])
async def favorite_ids(uid: int = Depends(current_user)) -> list[int]:
    return [aid for owner, aid in favorites if owner == uid]


@router.get("/favorites", tags=["Избранное"])
async def get_favorites(
    response: Response,
    page: int = Query(1, ge=1),
    limit: int = Query(3, ge=1, le=100),
    uid: int = Depends(current_user),
) -> list[AdResponse]:
    active = {ad.ad_id: ad for ad in ads
              if ad.status == "active" and users[ad.seller_id].is_active}
    items = [active[aid] for owner, aid in reversed(favorites)
             if owner == uid and aid in active]
    response.headers["X-Total-Count"] = str(len(items))
    start = (page - 1) * limit
    return items[start:start + limit]


def now():
    return datetime.now(timezone.utc)


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class MessageInput(Input):
    text: str = Field(min_length=1, max_length=2000)


chats = {}
chat_keys = {}
messages = {}
chat_ids = count(1)
message_ids = count(1)


def private_chat(chat_id: int, uid: int):
    chat = chats.get(chat_id)
    if not chat or uid not in (chat["buyer_id"], chat["seller_id"]):
        raise HTTPException(404, "Чат не найден")
    return chat


@router.post("/ads/{ad_id}/chat", tags=["Чаты"])
async def open_chat(ad_id: int, uid: int = Depends(current_user)):
    key = (uid, ad_id)
    if key in chat_keys:
        return chats[chat_keys[key]]
    ad = available_ad(ad_id, uid)
    cid = next(chat_ids)
    chats[cid] = dict(chat_id=cid, ad_id=ad_id, buyer_id=uid,
                      seller_id=ad.seller_id, created_at=now())
    chat_keys[key] = cid
    messages[cid] = []
    return chats[cid]


@router.get("/chats", tags=["Чаты"])
async def my_chats(uid: int = Depends(current_user)):
    return [
        dict(describe(c, uid), unread=sum(
            m["sender_id"] != uid and m["read_at"] is None
            for m in messages[c["chat_id"]]
        ))
        for c in reversed(chats.values()) if uid in (c["buyer_id"], c["seller_id"])
    ]


@router.get("/chats/{chat_id}/messages", tags=["Чаты"])
async def history(chat_id: int, uid: int = Depends(current_user)):
    private_chat(chat_id, uid)
    return messages[chat_id]


@router.post("/chats/{chat_id}/messages", tags=["Чаты"], status_code=201)
async def send(chat_id: int, data: MessageInput, uid: int = Depends(current_user)):
    private_chat(chat_id, uid)
    message = dict(message_id=next(message_ids), chat_id=chat_id,
                   sender_id=uid, text=data.text, sent_at=now(), read_at=None)
    messages[chat_id].append(message)
    return message


@router.patch("/chats/{chat_id}/read", tags=["Чаты"], status_code=204)
async def mark_read(chat_id: int, uid: int = Depends(current_user)):
    private_chat(chat_id, uid)
    for message in messages[chat_id]:
        if message["sender_id"] != uid and message["read_at"] is None:
            message["read_at"] = now()


deals = {}
deal_ids = count(1)


class CancelInput(Input):
    reason: str | None = None


def private_deal(deal_id: int, uid: int):
    deal = deals.get(deal_id)
    if not deal or uid not in (deal["buyer_id"], deal["seller_id"]):
        raise HTTPException(404, "Сделка не найдена")
    return deal


def set_status(ad: AdResponse, status: str):
    ad.status = status
    ad.updated_at = now()


@router.post("/ads/{ad_id}/deals", tags=["Сделки"], status_code=201)
async def request_deal(ad_id: int, uid: int = Depends(current_user)):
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


@router.get("/deals", tags=["Сделки"])
async def my_deals(uid: int = Depends(current_user)):
    return [
        dict(describe(d, uid), reviewed=(d["deal_id"], uid) in reviews)
        for d in reversed(deals.values()) if uid in (d["buyer_id"], d["seller_id"])
    ]


@router.patch("/deals/{deal_id}/accept", tags=["Сделки"])
async def accept(deal_id: int, uid: int = Depends(current_user)):
    deal = private_deal(deal_id, uid)
    if uid != deal["seller_id"]:
        raise HTTPException(403, "Принять заявку может только продавец")
    if deal["status"] != "pending":
        raise HTTPException(409, "Заявка уже обработана")
    deal.update(status="accepted", accepted_at=now())
    return deal


@router.patch("/deals/{deal_id}/cancel", tags=["Сделки"])
async def cancel(deal_id: int, data: CancelInput | None = None,
                 uid: int = Depends(current_user)):
    deal = private_deal(deal_id, uid)
    if deal["status"] not in ("pending", "accepted"):
        raise HTTPException(409, "Сделка уже закрыта")
    ad = find_ad(deal["ad_id"])
    deal.update(status="cancelled", cancelled_at=now(),
                cancelled_by_user_id=uid, cancel_reason=data.reason if data else None)
    set_status(ad, "active")
    return deal


@router.patch("/deals/{deal_id}/confirm", tags=["Сделки"])
async def confirm(deal_id: int, uid: int = Depends(current_user)):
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


class ReviewInput(Input):
    rating: int = Field(ge=1, le=5, strict=True)
    comment: str | None = None


reviews = {}


@router.post("/deals/{deal_id}/reviews", tags=["Отзывы"], status_code=201)
async def review(deal_id: int, data: ReviewInput, uid: int = Depends(current_user)):
    deal = private_deal(deal_id, uid)
    if deal["status"] != "completed":
        raise HTTPException(409, "Дождитесь завершения сделки")
    if (deal_id, uid) in reviews:
        raise HTTPException(409, "Вы уже оставили отзыв")
    entry = dict(deal_id=deal_id, author_id=uid, created_at=now(), **data.model_dump())
    reviews[deal_id, uid] = entry
    return entry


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


@router.get("/users/{user_id}/reviews", tags=["Отзывы"])
async def user_reviews(user_id: int):
    return received(user_id)


@router.get("/users/{user_id}/public", tags=["Профили"])
async def public_profile(user_id: int):
    items = received(user_id)
    profile = profiles[user_id]
    rating = sum(item["rating"] for item in items) / len(items) if items else None
    return dict(user_id=user_id, display_name=profile.display_name,
                avatar_url=profile.avatar_url, city=profile.city,
                rating=rating, review_count=len(items),
                ads=[a for a in ads if a.seller_id == user_id and a.status == "active"])


def describe(item, uid):
    other = item["seller_id"] if uid == item["buyer_id"] else item["buyer_id"]
    return dict(item, title=find_ad(item["ad_id"]).title,
                partner_id=other, partner=profiles[other].display_name)
