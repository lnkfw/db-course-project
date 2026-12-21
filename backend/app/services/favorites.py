from ..schemas.ad import AdResponse
from ..storage import ads, favorites, users
from .ads import available_ad


def add_favorite(ad_id: int, uid: int):
    available_ad(ad_id, uid)
    favorites[uid, ad_id] = None


def remove_favorite(ad_id: int, uid: int):
    favorites.pop((uid, ad_id), None)


def favorite_ids(uid: int) -> list[int]:
    return [aid for owner, aid in favorites if owner == uid]


def get_favorites(page: int, limit: int, uid: int) -> tuple[list[AdResponse], int]:
    active = {ad.ad_id: ad for ad in ads
              if ad.status == "active" and users[ad.seller_id].is_active}
    items = [active[aid] for owner, aid in reversed(favorites)
             if owner == uid and aid in active]
    start = (page - 1) * limit
    return items[start:start + limit], len(items)
