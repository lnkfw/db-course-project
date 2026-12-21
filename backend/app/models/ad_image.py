from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AdImage(Base):
    __tablename__ = "ad_images"
    __table_args__ = (
        CheckConstraint("sort_order >= 0", name="ad_images_sort_order_check"),
        UniqueConstraint("ad_id", "sort_order", name="unique_ad_images_ad_sort_order"),
    )

    image_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    ad_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("ads.ad_id", name="fk_ad_images_ad", ondelete="CASCADE", onupdate="NO ACTION"),
    )
    image_url: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(SmallInteger)
