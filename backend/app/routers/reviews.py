from fastapi import APIRouter, Depends

from ..schemas.review import ReviewInput
from ..storage import use_postgres

if use_postgres:
    from ...repositories import trades as reviews
else:
    from ..services import reviews
from .auth import current_user

router = APIRouter()


@router.post("/deals/{deal_id}/reviews", tags=["Отзывы"], status_code=201)
def review(deal_id: int, data: ReviewInput, uid: int = Depends(current_user)):
    return reviews.review(deal_id, data, uid)


@router.get("/users/{user_id}/reviews", tags=["Отзывы"])
def user_reviews(user_id: int):
    return reviews.received(user_id)
