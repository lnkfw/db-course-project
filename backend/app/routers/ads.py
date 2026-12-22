from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from ..schemas.ad import (
    AdCreate,
    AdResponse,
    AdUpdate,
    AdVisibilityUpdate
)
from ...repositories import catalog
from .auth import current_user

router = APIRouter(prefix="/ads", tags=["Объявления"])


@router.get("")
def get_ads(
    response: Response,
    q: str = "",
    category_id: int | None = Query(None, gt=0),
    sort: Literal["newest", "price_asc", "price_desc"] = "newest",
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=100),
) -> list[AdResponse]:
    items, total = catalog.catalog(page, limit, q, category_id, sort)
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/my")
def get_my_ads(
    response: Response,
    uid: int = Depends(current_user),
    status: Literal[
        "active",
        "hidden",
        "reserved",
        "sold"
    ] | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=100)
) -> list[AdResponse]:
    items, total = catalog.catalog(page, limit, uid=uid, status=status)
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/my/{ad_id}")
def get_my_ad(ad_id: int, uid: int = Depends(current_user)) -> AdResponse:
    return catalog.details(ad_id, uid)


@router.get("/{ad_id}")
def get_ad(ad_id: int) -> AdResponse:
    return catalog.details(ad_id)


@router.post("", status_code=201)
def create_ad(data: AdCreate, uid: int = Depends(current_user)) -> AdResponse:
    return catalog.save(uid, data)


@router.patch("/{ad_id}")
def update_ad(ad_id: int, data: AdUpdate, uid: int = Depends(current_user)) -> AdResponse:
    return catalog.save(uid, data, ad_id)


@router.patch("/{ad_id}/visibility")
def change_ad_visibility(
    ad_id: int,
    data: AdVisibilityUpdate,
    uid: int = Depends(current_user)
) -> AdResponse:
    return catalog.save(uid, data, ad_id)
