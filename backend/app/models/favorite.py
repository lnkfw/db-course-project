from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    PrimaryKeyConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (
        PrimaryKeyConstraint("user_id", "ad_id", name="pk_favorites"),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_favorites_user", ondelete="CASCADE", onupdate="NO ACTION"),
        primary_key=True,
    )
    ad_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("ads.ad_id", name="fk_favorites_ad", ondelete="CASCADE", onupdate="NO ACTION"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
    )
