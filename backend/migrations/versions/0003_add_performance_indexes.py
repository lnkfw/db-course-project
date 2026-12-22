from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


INDEXES = [
    """
    CREATE INDEX IF NOT EXISTS ix_ads_status_category_created
        ON ads (status, category_id, created_at DESC)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_deals_buyer_created
        ON deals (buyer_id, created_at DESC)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_deals_ad_status
        ON deals (ad_id, status)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_favorites_ad
        ON favorites (ad_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_chats_ad
        ON chats (ad_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_messages_chat_sent
        ON messages (chat_id, sent_at DESC)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_reviews_author
        ON reviews (author_id)
    """,
]

INDEX_NAMES = [
    "ix_ads_status_category_created",
    "ix_deals_buyer_created",
    "ix_deals_ad_status",
    "ix_favorites_ad",
    "ix_chats_ad",
    "ix_messages_chat_sent",
    "ix_reviews_author",
]


def upgrade() -> None:
    for statement in INDEXES:
        op.execute(sa.text(statement))


def downgrade() -> None:
    for name in reversed(INDEX_NAMES):
        op.execute(sa.text(f"DROP INDEX IF EXISTS {name}"))
