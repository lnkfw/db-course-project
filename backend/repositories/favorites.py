from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from ..app.core.database import SessionLocal
from ..app.models import Ad, Favorite
from .catalog import available, paginate, published


def add_favorite(ad_id, uid):
    with SessionLocal.begin() as db:
        available(db, ad_id, uid)
        db.execute(insert(Favorite).values(user_id=uid, ad_id=ad_id).on_conflict_do_nothing())


def remove_favorite(ad_id, uid):
    with SessionLocal.begin() as db:
        db.execute(delete(Favorite).where(Favorite.user_id == uid, Favorite.ad_id == ad_id))


def favorite_ids(uid):
    with SessionLocal() as db:
        return list(db.scalars(select(Favorite.ad_id).where(Favorite.user_id == uid)))


def get_favorites(page, limit, uid):
    query = published().join(Favorite, Favorite.ad_id == Ad.ad_id).where(
        Favorite.user_id == uid
    ).order_by(Favorite.created_at.desc(), Favorite.ad_id.desc())
    with SessionLocal() as db:
        return paginate(db, query, page, limit)
