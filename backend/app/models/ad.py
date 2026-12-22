from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Ad(Base):
    __tablename__ = "ads"
    __table_args__ = (
        CheckConstraint("BTRIM(title) <> ''", name="ads_title_check"),
        CheckConstraint("BTRIM(description) <> ''", name="ads_description_check"),
        CheckConstraint("price >= 0", name="ads_price_check"),
        CheckConstraint("status IN ('active', 'reserved', 'hidden', 'sold')", name="ads_status_check"),
    )

    ad_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    seller_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_ads_seller", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    category_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("categories.category_id", name="fk_ads_category", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
    )
