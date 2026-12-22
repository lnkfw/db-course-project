from datetime import datetime, timezone

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from ..schemas.ad import (
    AdCreate,
    AdResponse,
    AdUpdate,
    AdVisibilityUpdate
)

from ..storage import ads, ad_ids, categories, use_postgres

if use_postgres:
    from ...repositories import catalog
from .auth import current_user
from ..services.images import check_images

router = APIRouter(prefix="/ads", tags=["Объявления"])



def make_ad(data: AdCreate, seller_id: int) -> AdResponse:
    now = datetime.now(timezone.utc)
    return AdResponse(
        **data.model_dump(), ad_id=next(ad_ids), seller_id=seller_id,
        status="active", created_at=now, updated_at=now
    )


def check_category(category_id: int) -> None:
    category = categories.get(category_id)
    if category is None:
        raise HTTPException(422, "Категория не существует")
    if not category.is_active:
        raise HTTPException(422, "Выберите активную категорию")


@router.get("")
def get_ads(
    response: Response,
    q: str = "",
    category_id: int | None = Query(None, gt=0),
    sort: Literal["newest", "price_asc", "price_desc"] = "newest",
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=100),
) -> list[AdResponse]:
    if use_postgres:
        items, total = catalog.catalog(page, limit, q, category_id, sort)
        response.headers["X-Total-Count"] = str(total)
        return items
    term = q.strip().casefold()
    matches = [ad for ad in ads if ad.status == "active"
            and (category_id is None or ad.category_id == category_id)
            and term in f"{ad.title} {ad.description}".casefold()]
    if sort == "newest":
        matches.sort(key=lambda ad: ad.ad_id, reverse=True)
    else:
        matches.sort(key=lambda ad: (ad.price, ad.ad_id), reverse=sort == "price_desc")
    response.headers["X-Total-Count"] = str(len(matches))
    start = (page - 1) * limit
    return matches[start:start + limit]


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

    if use_postgres:
        items, total = catalog.catalog(page, limit, uid=uid, status=status)
        response.headers["X-Total-Count"] = str(total)
        return items
    my_ads = [
        ad for ad in ads
        if ad.seller_id == uid
        and (status is None or ad.status == status)
    ]

    my_ads.sort(
        key=lambda ad: ad.ad_id,
        reverse=True
    )

    response.headers["X-Total-Count"] = str(len(my_ads))

    start = (page - 1) * limit

    return my_ads[start:start + limit]


@router.get("/my/{ad_id}")
def get_my_ad(ad_id: int, uid: int = Depends(current_user)) -> AdResponse:
    if use_postgres:
        return catalog.details(ad_id, uid)
    for ad in ads:
        if ad.ad_id == ad_id and ad.seller_id == uid:
            return ad
    raise HTTPException(404, "Объявление не найдено")


@router.get("/{ad_id}")
def get_ad(ad_id: int) -> AdResponse:
    if use_postgres:
        return catalog.details(ad_id)
    for ad in ads:
        if ad.ad_id == ad_id and ad.status == "active":
            return ad
    raise HTTPException(404, "Объявление не найдено")




@router.post("", status_code=201)
def create_ad(data: AdCreate, uid: int = Depends(current_user)) -> AdResponse:
    if use_postgres:
        return catalog.save(uid, data)
    check_category(data.category_id)
    check_images(data.image_urls, uid)
    ad = make_ad(data, seller_id=uid)
    ads.insert(0, ad)
    return ad

@router.patch("/{ad_id}")
def update_ad(ad_id: int, data: AdUpdate, uid: int = Depends(current_user)) -> AdResponse:

    if use_postgres:
        return catalog.save(uid, data, ad_id)
    for index, ad in enumerate(ads):
        if ad.ad_id == ad_id:
            if ad.seller_id != uid:
                raise HTTPException(
                    status_code=403,
                    detail="Нельзя редактировать чужое объявление"
                )

            if ad.status not in ("active", "hidden"):
                raise HTTPException(
                    status_code=409,
                    detail="Нельзя редактировать зарезервированное или проданное объявление"
                )
            
            changes = data.model_dump(exclude_unset=True)

            if not changes:
                raise HTTPException(
                    status_code=422,
                    detail="Не указаны данные изменения"
                )

            if None in changes.values():
                raise HTTPException(
                    status_code=422,
                    detail="Поля объявления не могут быть пустыми"
                )

            check_images(changes.get("image_urls", []), uid)
            check_category(changes.get("category_id", ad.category_id))
            changes["updated_at"] = datetime.now(timezone.utc)

            updated_ad = AdResponse(
                **{**ad.model_dump(), **changes}
            )

            ads[index] = updated_ad

            return updated_ad

    raise HTTPException(
        status_code=404,
        detail="Объявление не найдено"
    )

@router.patch("/{ad_id}/visibility")
def change_ad_visibility(
    ad_id: int,
    data: AdVisibilityUpdate,
    uid: int = Depends(current_user)
) -> AdResponse:

    if use_postgres:
        return catalog.save(uid, data, ad_id)
    for index, ad in enumerate(ads):

        if ad.ad_id != ad_id:
            continue

        if ad.seller_id != uid:
            raise HTTPException(
                status_code=403,
                detail="Нельзя изменять чужое объявление"
            )

        if ad.status not in ("active", "hidden"):
            raise HTTPException(
                status_code=409,
                detail="Нельзя изменить видимость этого объявления"
            )

        if ad.status == data.status:
            return ad

        if data.status == "active":
            check_category(ad.category_id)

        updated_ad = ad.model_copy(
            update={
                "status": data.status,
                "updated_at": datetime.now(timezone.utc)
            }
        )

        ads[index] = updated_ad

        return updated_ad

    raise HTTPException(
        status_code=404,
        detail="Объявление не найдено"
    )