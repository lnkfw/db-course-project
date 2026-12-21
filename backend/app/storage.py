from datetime import datetime, timezone
from itertools import count

from .schemas.category import CategoryResponse
from .schemas.ad import AdResponse
from .schemas.user import ProfileResponse, UserResponse

category_names = {
    1: "Электроника",
    2: "Спорт",
    3: "Для дома",
    4: "Одежда",
    5: "Транспорт",
    6: "Книги",
}

categories = {
    key: CategoryResponse(category_id=key, name=name, created_at=datetime.now(timezone.utc))
    for key, name in category_names.items()
}

ads: list[AdResponse] = []
ad_ids = count(1)
user_ids = count(1)
users: dict[int, UserResponse] = {}
profiles: dict[int, ProfileResponse] = {}
credentials: dict[str, tuple[int, str]] = {}

favorites: dict[tuple[int, int], None] = {}
chats = {}
chat_keys = {}
messages = {}
chat_ids = count(1)
message_ids = count(1)
deals = {}
deal_ids = count(1)
reviews = {}
