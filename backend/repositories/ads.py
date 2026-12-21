from ..app.schemas.ad import AdResponse
from ..app.storage import ads


def get_by_id(ad_id: int) -> AdResponse | None:
    return next((ad for ad in ads if ad.ad_id == ad_id), None)


def active_by_seller(user_id: int) -> list[AdResponse]:
    return [ad for ad in ads if ad.seller_id == user_id and ad.status == "active"]
