CREATE INDEX IF NOT EXISTS ix_ads_status_category_created
    ON ads (status, category_id, created_at DESC);

CREATE INDEX IF NOT EXISTS ix_deals_buyer_created
    ON deals (buyer_id, created_at DESC);

CREATE INDEX IF NOT EXISTS ix_deals_ad_status
    ON deals (ad_id, status);

CREATE INDEX IF NOT EXISTS ix_favorites_ad
    ON favorites (ad_id);

CREATE INDEX IF NOT EXISTS ix_chats_ad
    ON chats (ad_id);

CREATE INDEX IF NOT EXISTS ix_messages_chat_sent
    ON messages (chat_id, sent_at DESC);

CREATE INDEX IF NOT EXISTS ix_reviews_author
    ON reviews (author_id);

ANALYZE ads;
ANALYZE deals;
ANALYZE favorites;
ANALYZE chats;
ANALYZE messages;
ANALYZE reviews;
