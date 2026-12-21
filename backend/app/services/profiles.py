from ...repositories.ads import active_by_seller
from ..storage import profiles
from .reviews import received


def public_profile(user_id: int):
    items = received(user_id)
    profile = profiles[user_id]
    rating = sum(item["rating"] for item in items) / len(items) if items else None
    return dict(user_id=user_id, display_name=profile.display_name,
                avatar_url=profile.avatar_url, city=profile.city,
                rating=rating, review_count=len(items),
                ads=active_by_seller(user_id))
