from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Deal(Base):
    __tablename__ = "deals"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'accepted', 'completed', 'cancelled')", name="deals_status_check"),
        CheckConstraint("deal_price >= 0", name="deals_deal_price_check"),
        Index(
            "unique_deals_one_active_per_ad",
            "ad_id",
            unique=True,
            postgresql_where=text("status IN ('pending', 'accepted')"),
        ),
    )

    deal_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    ad_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("ads.ad_id", name="fk_deals_ad", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    buyer_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_deals_buyer", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    status: Mapped[str] = mapped_column(String(20), server_default=text("'pending'"))
    deal_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    buyer_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    seller_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by_user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_deals_cancelled_by", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    cancel_reason: Mapped[str | None] = mapped_column(Text)
