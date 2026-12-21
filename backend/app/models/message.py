from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint(
            "read_at IS NULL OR read_at >= sent_at",
            name="check_messages_read_after_sent",
        ),
        CheckConstraint("CHAR_LENGTH(BTRIM(body)) BETWEEN 1 AND 2000", name="messages_body_check"),
    )

    message_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.chat_id", name="fk_messages_chat", ondelete="CASCADE", onupdate="NO ACTION"),
    )
    sender_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_messages_sender", ondelete="RESTRICT", onupdate="NO ACTION"),
    )
    body: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("NOW()"),
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
