"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-21 21:59:47.230106

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES = [
    """
    CREATE TABLE users (
        user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        email VARCHAR(255) NOT NULL,
        password_hash VARCHAR(255) NOT NULL,
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE categories (
        category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        name VARCHAR(100) NOT NULL CHECK (BTRIM(name) <> ''),
        description TEXT,
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    """
    CREATE TABLE user_profiles (
        user_id BIGINT PRIMARY KEY,
        display_name VARCHAR(100) NOT NULL,
        phone VARCHAR(20) UNIQUE,
        city VARCHAR(100),
        avatar_url TEXT,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT fk_user_profiles_user
            FOREIGN KEY (user_id)
            REFERENCES users (user_id)
            ON DELETE CASCADE
            ON UPDATE NO ACTION
    )
    """,
    """
    CREATE TABLE ads (
        ad_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        seller_id BIGINT NOT NULL,
        category_id BIGINT NOT NULL,
        title VARCHAR(150) NOT NULL CHECK (BTRIM(title) <> ''),
        description TEXT NOT NULL CHECK (BTRIM(description) <> ''),
        price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
        status VARCHAR(20) NOT NULL DEFAULT 'active'
            CHECK (status IN ('active', 'reserved', 'hidden', 'sold')),
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT fk_ads_seller
            FOREIGN KEY (seller_id)
            REFERENCES users (user_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT fk_ads_category
            FOREIGN KEY (category_id)
            REFERENCES categories (category_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION
    )
    """,
    """
    CREATE TABLE ad_images (
        image_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        ad_id BIGINT NOT NULL,
        image_url TEXT NOT NULL,
        sort_order SMALLINT NOT NULL CHECK (sort_order >= 0),
        CONSTRAINT fk_ad_images_ad
            FOREIGN KEY (ad_id)
            REFERENCES ads (ad_id)
            ON DELETE CASCADE
            ON UPDATE NO ACTION,
        CONSTRAINT unique_ad_images_ad_sort_order
            UNIQUE (ad_id, sort_order)
    )
    """,
    """
    CREATE TABLE favorites (
        user_id BIGINT NOT NULL,
        ad_id BIGINT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT pk_favorites
            PRIMARY KEY (user_id, ad_id),
        CONSTRAINT fk_favorites_user
            FOREIGN KEY (user_id)
            REFERENCES users (user_id)
            ON DELETE CASCADE
            ON UPDATE NO ACTION,
        CONSTRAINT fk_favorites_ad
            FOREIGN KEY (ad_id)
            REFERENCES ads (ad_id)
            ON DELETE CASCADE
            ON UPDATE NO ACTION
    )
    """,
    """
    CREATE TABLE chats (
        chat_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        ad_id BIGINT NOT NULL,
        buyer_id BIGINT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT fk_chats_ad
            FOREIGN KEY (ad_id)
            REFERENCES ads (ad_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT fk_chats_buyer
            FOREIGN KEY (buyer_id)
            REFERENCES users (user_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT unique_chats_ad_buyer
            UNIQUE (ad_id, buyer_id)
    )
    """,
    """
    CREATE TABLE messages (
        message_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        chat_id BIGINT NOT NULL,
        sender_id BIGINT NOT NULL,
        body TEXT NOT NULL
            CHECK (CHAR_LENGTH(BTRIM(body)) BETWEEN 1 AND 2000),
        sent_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        read_at TIMESTAMPTZ,
        CONSTRAINT fk_messages_chat
            FOREIGN KEY (chat_id)
            REFERENCES chats (chat_id)
            ON DELETE CASCADE
            ON UPDATE NO ACTION,
        CONSTRAINT fk_messages_sender
            FOREIGN KEY (sender_id)
            REFERENCES users (user_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT check_messages_read_after_sent
            CHECK (read_at IS NULL OR read_at >= sent_at)
    )
    """,
    """
    CREATE TABLE deals (
        deal_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        ad_id BIGINT NOT NULL,
        buyer_id BIGINT NOT NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'accepted', 'completed', 'cancelled')),
        deal_price NUMERIC(12, 2) NOT NULL CHECK (deal_price >= 0),
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        accepted_at TIMESTAMPTZ,
        buyer_confirmed_at TIMESTAMPTZ,
        seller_confirmed_at TIMESTAMPTZ,
        completed_at TIMESTAMPTZ,
        cancelled_at TIMESTAMPTZ,
        cancelled_by_user_id BIGINT,
        cancel_reason TEXT,
        CONSTRAINT fk_deals_ad
            FOREIGN KEY (ad_id)
            REFERENCES ads (ad_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT fk_deals_buyer
            FOREIGN KEY (buyer_id)
            REFERENCES users (user_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT fk_deals_cancelled_by
            FOREIGN KEY (cancelled_by_user_id)
            REFERENCES users (user_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION
    )
    """,
    """
    CREATE UNIQUE INDEX unique_deals_one_active_per_ad
        ON deals (ad_id)
        WHERE status IN ('pending', 'accepted')
    """,
    """
    CREATE TABLE reviews (
        review_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        deal_id BIGINT NOT NULL,
        author_id BIGINT NOT NULL,
        rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
        comment TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        CONSTRAINT fk_reviews_deal
            FOREIGN KEY (deal_id)
            REFERENCES deals (deal_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT fk_reviews_author
            FOREIGN KEY (author_id)
            REFERENCES users (user_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION,
        CONSTRAINT unique_reviews_deal_author
            UNIQUE (deal_id, author_id)
    )
    """,
    """
    CREATE TABLE audit_log (
        audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        entity_type VARCHAR(30) NOT NULL
            CHECK (entity_type IN ('ads', 'deals')),
        entity_id BIGINT NOT NULL,
        operation_type VARCHAR(10) NOT NULL
            CHECK (operation_type IN ('INSERT', 'UPDATE', 'DELETE')),
        changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        old_data JSONB,
        new_data JSONB,
        actor_user_id BIGINT,
        CONSTRAINT fk_audit_log_actor
            FOREIGN KEY (actor_user_id)
            REFERENCES users (user_id)
            ON DELETE RESTRICT
            ON UPDATE NO ACTION
    )
    """,
    """
    CREATE UNIQUE INDEX unique_users_email_lower
        ON users (LOWER(email))
    """,
    """
    CREATE UNIQUE INDEX unique_categories_name_lower
        ON categories (LOWER(name))
    """,
]


def upgrade() -> None:
    """Upgrade schema."""
    for statement in TABLES:
        op.execute(sa.text(statement))


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        sa.text(
            """
            DROP TABLE IF EXISTS
                audit_log,
                reviews,
                deals,
                messages,
                chats,
                favorites,
                ad_images,
                ads,
                user_profiles,
                categories,
                users
            CASCADE
            """
        )
    )
