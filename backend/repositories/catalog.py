from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import delete, func, select

from ..app.core.database import SessionLocal, set_actor
from ..app.models import Ad, AdImage, Category, User
from ..app.schemas.ad import AdResponse
from ..app.services.images import check_images


def with_images(db, rows):
    records = list(rows)
    urls = defaultdict(list)
    if records:
        images = select(AdImage.ad_id, AdImage.image_url).where(
            AdImage.ad_id.in_([ad.ad_id for ad in records])
        ).order_by(AdImage.ad_id, AdImage.sort_order)
        for aid, url in db.execute(images):
            urls[aid].append(url)
    return [AdResponse.model_validate(ad).model_copy(update={"image_urls": urls[ad.ad_id]})
            for ad in records]


def published():
    return select(Ad).join(User, User.user_id == Ad.seller_id).where(
        Ad.status == "active", User.is_active
    )


def paginate(db, query, page, limit):
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.scalars(query.offset((page - 1) * limit).limit(limit))
    return with_images(db, rows), total


def catalog(page, limit, q="", category_id=None, sort="newest", uid=None, status=None):
    query = published() if uid is None else select(Ad).where(Ad.seller_id == uid)
    if status:
        query = query.where(Ad.status == status)
    if category_id:
        query = query.where(Ad.category_id == category_id)
    if q.strip():
        query = query.where((Ad.title + " " + Ad.description).icontains(q.strip(), autoescape=True))
    order = {
        "newest": (Ad.created_at.desc(), Ad.ad_id.desc()),
        "price_asc": (Ad.price, Ad.ad_id),
        "price_desc": (Ad.price.desc(), Ad.ad_id.desc()),
    }
    with SessionLocal() as db:
        return paginate(db, query.order_by(*order[sort]), page, limit)


def details(ad_id, uid=None):
    query = published() if uid is None else select(Ad).where(Ad.seller_id == uid)
    with SessionLocal() as db:
        row = db.scalar(query.where(Ad.ad_id == ad_id))
        if row is None:
            raise HTTPException(404, "Объявление не найдено")
        return with_images(db, [row])[0]


def active_by_seller(uid):
    with SessionLocal() as db:
        return with_images(db, db.scalars(published().where(Ad.seller_id == uid)))


def available(db, aid, uid):
    ad = db.scalar(published().where(Ad.ad_id == aid).with_for_update(read=True, of=Ad))
    if ad is None:
        raise HTTPException(404, "Объявление недоступно")
    if ad.seller_id == uid:
        raise HTTPException(403, "Это ваше объявление")
    return ad


def save(uid, data, ad_id=None):
    changes = data.model_dump(exclude_unset=True)
    if not changes or None in changes.values():
        raise HTTPException(422, "Укажите корректные данные объявления")
    urls = changes.pop("image_urls", None)
    if urls is not None:
        check_images(urls, uid)
    with SessionLocal.begin() as db:
        set_actor(db, uid)
        if ad_id is None:
            ad = Ad(seller_id=uid, **changes)
        else:
            ad = db.get(Ad, ad_id, with_for_update=True)
            if ad is None:
                raise HTTPException(404, "Объявление не найдено")
            if ad.seller_id != uid:
                raise HTTPException(403, "Нельзя изменять чужое объявление")
            if ad.status not in ("active", "hidden"):
                raise HTTPException(409, "Объявление зарезервировано или продано")
            if changes.get("status") == ad.status:
                return with_images(db, [ad])[0]
            for key, value in changes.items():
                setattr(ad, key, value)
            ad.updated_at = func.now()
        if changes.get("status") != "hidden":
            category = db.get(Category, ad.category_id)
            if not category or not category.is_active:
                raise HTTPException(422, "Выберите активную категорию")
        db.add(ad)
        db.flush()
        if urls is not None:
            db.execute(delete(AdImage).where(AdImage.ad_id == ad.ad_id))
            db.add_all(AdImage(ad_id=ad.ad_id, image_url=url, sort_order=i)
                       for i, url in enumerate(urls))
            db.flush()
        return with_images(db, [ad])[0]
