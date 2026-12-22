from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Chat(Base):
    __tablename__ = "chats"
    __table_args__ = (
        UniqueConstraint("ad_id", "buyer_id", name="unique_chats_ad_buyer"),
    )

    chat_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    ad_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("ads.ad_id", name="fk_chats_ad", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    buyer_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_chats_buyer", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
    )
