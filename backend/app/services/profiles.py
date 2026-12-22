from ...repositories.accounts import get_profile
from ...repositories.catalog import active_by_seller
from ...repositories.trades import received


def public_profile(user_id: int):
    items, count = received(user_id)
    profile = get_profile(user_id)
    rating = sum(item["rating"] for item in items) / len(items) if items else None
    return dict(user_id=user_id, display_name=profile.display_name,
                avatar_url=profile.avatar_url, city=profile.city,
                rating=rating, review_count=count,
                ads=active_by_seller(user_id))
