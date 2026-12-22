from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from ..schemas.review import ReviewInput
from ...repositories import trades as reviews
from .auth import current_user
from .pagination import pagination

router = APIRouter()


@router.post("/deals/{deal_id}/reviews", tags=["Отзывы"], status_code=201)
def review(deal_id: int, data: ReviewInput, uid: int = Depends(current_user)):
    return reviews.review(deal_id, data, uid)


@router.get("/users/{user_id}/reviews", tags=["Отзывы"])
def user_reviews(
    response: Response,
    user_id: int,
    paging=Depends(pagination),
    sort: Literal["oldest", "newest"] = "newest",
    rating: int | None = Query(None, ge=1, le=5),
):
    """Без page и limit возвращается весь список. X-Total-Count содержит размер выборки."""
    items, total = reviews.received(user_id, paging, sort, rating)
    response.headers["X-Total-Count"] = str(total)
    return items
