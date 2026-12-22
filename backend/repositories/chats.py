from fastapi import HTTPException
from sqlalchemy import case, func, select, update
from sqlalchemy.dialects.postgresql import insert

from ..app.core.database import SessionLocal, set_actor
from ..app.models import Ad, Chat, Message, UserProfile
from .catalog import available
from .pagination import fetch_page


def participants(uid):
    return (Chat.buyer_id == uid) | (Ad.seller_id == uid)


def check_member(db, chat_id, uid):
    query = select(Chat.chat_id).join(Ad).where(Chat.chat_id == chat_id, participants(uid))
    if db.scalar(query) is None:
        raise HTTPException(404, "Чат не найден")


def open_chat(ad_id, uid):
    query = select(Chat.__table__, Ad.seller_id).join_from(Chat, Ad).where(
        Chat.ad_id == ad_id, Chat.buyer_id == uid
    )
    with SessionLocal.begin() as db:
        existing = db.execute(query).mappings().first()
        if existing:
            return dict(existing)
        available(db, ad_id, uid)
        db.execute(insert(Chat).values(ad_id=ad_id, buyer_id=uid).on_conflict_do_nothing())
        return dict(db.execute(query).mappings().one())


def my_chats(uid, paging, sort, unread_only):
    partner = case((Chat.buyer_id == uid, Ad.seller_id), else_=Chat.buyer_id)
    unread = select(func.count(Message.message_id)).where(
        Message.chat_id == Chat.chat_id, Message.sender_id != uid, Message.read_at.is_(None)
    ).scalar_subquery()
    query = select(
        Chat.__table__, Ad.seller_id, Ad.title, partner.label("partner_id"),
        UserProfile.display_name.label("partner"), unread.label("unread")
    ).join_from(Chat, Ad).join(UserProfile, UserProfile.user_id == partner).where(
        participants(uid)
    )
    if unread_only:
        query = query.where(unread > 0)
    query = query.order_by(Chat.chat_id.desc() if sort == "newest" else Chat.chat_id)
    with SessionLocal() as db:
        return fetch_page(db, query, paging)


def serialize(message):
    return dict(message_id=message.message_id, chat_id=message.chat_id,
                sender_id=message.sender_id, text=message.body,
                sent_at=message.sent_at, read_at=message.read_at)


def history(chat_id, uid, paging, sort, q):
    with SessionLocal() as db:
        check_member(db, chat_id, uid)
        query = select(
            Message.message_id, Message.chat_id, Message.sender_id,
            Message.body.label("text"), Message.sent_at, Message.read_at
        ).where(Message.chat_id == chat_id)
        if q.strip():
            query = query.where(Message.body.icontains(q.strip(), autoescape=True))
        query = query.order_by(Message.message_id.desc() if sort == "newest" else Message.message_id)
        return fetch_page(db, query, paging)


def send(chat_id, data, uid):
    with SessionLocal.begin() as db:
        check_member(db, chat_id, uid)
        message = Message(chat_id=chat_id, sender_id=uid, body=data.text)
        db.add(message)
        db.flush()
        return serialize(message)


def mark_read(chat_id, uid, message_ids=None):
    with SessionLocal.begin() as db:
        check_member(db, chat_id, uid)
        set_actor(db, uid)
        query = update(Message).where(
            Message.chat_id == chat_id, Message.sender_id != uid, Message.read_at.is_(None)
        )
        if message_ids is not None:
            query = query.where(Message.message_id.in_(message_ids))
        db.execute(query.values(read_at=func.greatest(Message.sent_at, func.clock_timestamp())))
