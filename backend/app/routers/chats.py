from fastapi import APIRouter, Depends

from ..schemas.message import MessageInput
from ..storage import use_postgres

if use_postgres:
    from ...repositories import chats
else:
    from ..services import chats
from .auth import current_user

router = APIRouter()


@router.post("/ads/{ad_id}/chat", tags=["Чаты"])
def open_chat(ad_id: int, uid: int = Depends(current_user)):
    return chats.open_chat(ad_id, uid)


@router.get("/chats", tags=["Чаты"])
def my_chats(uid: int = Depends(current_user)):
    return chats.my_chats(uid)


@router.get("/chats/{chat_id}/messages", tags=["Чаты"])
def history(chat_id: int, uid: int = Depends(current_user)):
    return chats.history(chat_id, uid)


@router.post("/chats/{chat_id}/messages", tags=["Чаты"], status_code=201)
def send(chat_id: int, data: MessageInput, uid: int = Depends(current_user)):
    return chats.send(chat_id, data, uid)


@router.patch("/chats/{chat_id}/read", tags=["Чаты"], status_code=204)
def mark_read(chat_id: int, uid: int = Depends(current_user)):
    return chats.mark_read(chat_id, uid)
