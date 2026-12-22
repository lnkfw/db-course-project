from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from ..schemas.message import MessageInput
from ...repositories import chats
from .auth import current_user
from .pagination import pagination

router = APIRouter()


@router.post("/ads/{ad_id}/chat", tags=["Чаты"])
def open_chat(ad_id: int, uid: int = Depends(current_user)):
    return chats.open_chat(ad_id, uid)


@router.get("/chats", tags=["Чаты"])
def my_chats(
    response: Response,
    uid: int = Depends(current_user),
    paging=Depends(pagination),
    sort: Literal["oldest", "newest"] = "newest",
    unread_only: bool = False,
):
    """Без page и limit возвращается весь список. X-Total-Count содержит размер выборки."""
    items, total = chats.my_chats(uid, paging, sort, unread_only)
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/chats/{chat_id}/messages", tags=["Чаты"])
def history(
    response: Response,
    chat_id: int,
    uid: int = Depends(current_user),
    paging=Depends(pagination),
    sort: Literal["oldest", "newest"] = "oldest",
    q: str = Query("", max_length=200),
):
    """Без page и limit возвращается весь список. X-Total-Count содержит размер выборки."""
    items, total = chats.history(chat_id, uid, paging, sort, q)
    response.headers["X-Total-Count"] = str(total)
    return items


@router.post("/chats/{chat_id}/messages", tags=["Чаты"], status_code=201)
def send(chat_id: int, data: MessageInput, uid: int = Depends(current_user)):
    return chats.send(chat_id, data, uid)


@router.patch("/chats/{chat_id}/read", tags=["Чаты"], status_code=204)
def mark_read(
    chat_id: int,
    uid: int = Depends(current_user),
    message_ids: list[int] | None = Query(None, max_length=100, description="ID сообщений открытой страницы"),
):
    return chats.mark_read(chat_id, uid, message_ids)
