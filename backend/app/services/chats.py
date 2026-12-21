from fastapi import HTTPException

from ..schemas.message import MessageInput
from ..storage import chat_ids, chat_keys, chats, message_ids, messages
from .ads import available_ad, describe_with_partner
from .common import now


def private_chat(chat_id: int, uid: int):
    chat = chats.get(chat_id)
    if not chat or uid not in (chat["buyer_id"], chat["seller_id"]):
        raise HTTPException(404, "Чат не найден")
    return chat


def open_chat(ad_id: int, uid: int):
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


def my_chats(uid: int):
    return [
        dict(describe_with_partner(c, uid), unread=sum(
            m["sender_id"] != uid and m["read_at"] is None
            for m in messages[c["chat_id"]]
        ))
        for c in reversed(chats.values()) if uid in (c["buyer_id"], c["seller_id"])
    ]


def history(chat_id: int, uid: int):
    private_chat(chat_id, uid)
    return messages[chat_id]


def send(chat_id: int, data: MessageInput, uid: int):
    private_chat(chat_id, uid)
    message = dict(message_id=next(message_ids), chat_id=chat_id,
                   sender_id=uid, text=data.text, sent_at=now(), read_at=None)
    messages[chat_id].append(message)
    return message


def mark_read(chat_id: int, uid: int):
    private_chat(chat_id, uid)
    for message in messages[chat_id]:
        if message["sender_id"] != uid and message["read_at"] is None:
            message["read_at"] = now()
