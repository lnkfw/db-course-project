from fastapi import APIRouter

from ..services import profiles

router = APIRouter()


@router.get("/users/{user_id}/public", tags=["Профили"])
async def public_profile(user_id: int):
    return profiles.public_profile(user_id)
