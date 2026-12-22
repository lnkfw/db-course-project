from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class CategoryReport(BaseModel):
    category_id: int
    category_name: str
    active_ads_count: int
    average_asking_price: Decimal | None
    min_price: Decimal | None
    max_price: Decimal | None


class SellerReport(BaseModel):
    seller_rank: int
    seller_id: int
    completed_deals: int
    average_rating: Decimal | None
    review_count: int


class FunnelReport(BaseModel):
    ads_count: int
    chats_count: int
    deals_count: int
    completed_count: int
    reviews_count: int


class PriceEvent(BaseModel):
    changed_at: datetime
    old_price: Decimal | None
    new_price: Decimal
