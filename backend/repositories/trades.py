"""PostgreSQL owns all changes to deals and reviews."""
from fastapi import HTTPException
from sqlalchemy import case, exists, or_, select, text

from ..app.core.database import SessionLocal
from .pagination import fetch_page
from ..app.models import Ad, Deal, Review, UserProfile, User


def participants(uid):
    return or_(Deal.buyer_id == uid, Ad.seller_id == uid)


def deal_query(uid):
    partner = case((Deal.buyer_id == uid, Ad.seller_id), else_=Deal.buyer_id)
    reviewed = exists().where(Review.deal_id == Deal.deal_id, Review.author_id == uid)
    return select(
        Deal.__table__, Ad.seller_id, Ad.title, partner.label("partner_id"),
        UserProfile.display_name.label("partner"), reviewed.label("reviewed")
    ).join_from(Deal, Ad).join(UserProfile, UserProfile.user_id == partner).where(participants(uid))


def my_deals(uid, paging, sort, status):
    query = deal_query(uid)
    if status:
        query = query.where(Deal.status == status)
    query = query.order_by(Deal.deal_id.desc() if sort == "newest" else Deal.deal_id)
    with SessionLocal() as db:
        return fetch_page(db, query, paging)


def change(query, uid, *, ad_id=None, deal_id=None, reason=None):
    with SessionLocal.begin() as db:
        if ad_id is not None:
            # Не резервировать товар, пока отсутствуют функции выхода из резерва.
            ready = db.scalar(text("""
                SELECT count(DISTINCT proname) = 4 FROM pg_proc
                WHERE pronamespace = 'public'::regnamespace AND proname IN
                    ('request_deal','accept_deal','cancel_deal','confirm_deal')
            """))
            if not ready:
                raise HTTPException(503, "Покупка временно недоступна. Функции сделок ещё не установлены.")
        result = db.scalar(text(query), dict(uid=uid, ad_id=ad_id, deal_id=deal_id, reason=reason))
        row = db.execute(deal_query(uid).where(Deal.deal_id == (result if ad_id is not None else deal_id)))
        return dict(row.mappings().one())


def request_deal(ad_id, uid):
    return change("SELECT public.request_deal(:ad_id, :uid)", uid, ad_id=ad_id)


def accept(deal_id, uid):
    return change("SELECT public.accept_deal(:deal_id, :uid)", uid, deal_id=deal_id)


def cancel(deal_id, data, uid):
    return change("SELECT public.cancel_deal(:deal_id, :uid, :reason)", uid,
                  deal_id=deal_id, reason=data.reason if data else None)


def confirm(deal_id, uid):
    return change("SELECT public.confirm_deal(:deal_id, :uid)", uid, deal_id=deal_id)


def received(user_id, paging=None, sort="newest", rating=None):
    with SessionLocal() as db:
        if not db.scalar(select(User.is_active).where(User.user_id == user_id)):
            raise HTTPException(404, "Пользователь не найден")
        query = select(Review.__table__).join_from(Review, Deal).join_from(Deal, Ad).where(
            participants(user_id), Review.author_id != user_id
        )
        if rating is not None:
            query = query.where(Review.rating == rating)
        query = query.order_by(Review.review_id.desc() if sort == "newest" else Review.review_id)
        return fetch_page(db, query, paging)


def review(deal_id, data, uid):
    with SessionLocal.begin() as db:
        rid = db.scalar(text("SELECT public.submit_review(:did, :uid, :rating, :comment)"),
                        dict(did=deal_id, uid=uid, rating=data.rating, comment=data.comment))
        row = db.execute(select(Review.__table__).where(Review.review_id == rid))
        return dict(row.mappings().one())
