from fastapi import APIRouter, Depends, Query, Response

from ..schemas.ad import AdResponse
from ..storage import use_postgres

if use_postgres:
    from ...repositories import favorites
else:
    from ..services import favorites
from .auth import current_user

router = APIRouter()


@router.put("/favorites/{ad_id}", tags=["Избранное"], status_code=204)
def add_favorite(ad_id: int, uid: int = Depends(current_user)):
    return favorites.add_favorite(ad_id, uid)


@router.delete("/favorites/{ad_id}", tags=["Избранное"], status_code=204)
def remove_favorite(ad_id: int, uid: int = Depends(current_user)):
    return favorites.remove_favorite(ad_id, uid)


@router.get("/favorites/ids", tags=["Избранное"])
def favorite_ids(uid: int = Depends(current_user)) -> list[int]:
    return favorites.favorite_ids(uid)


@router.get("/favorites", tags=["Избранное"])
def get_favorites(
    response: Response,
    page: int = Query(1, ge=1),
    limit: int = Query(3, ge=1, le=100),
    uid: int = Depends(current_user),
) -> list[AdResponse]:
    items, total = favorites.get_favorites(page, limit, uid)
    response.headers["X-Total-Count"] = str(total)
    return items
