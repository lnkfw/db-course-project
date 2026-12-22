DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ads_app') THEN
        CREATE ROLE ads_app
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOREPLICATION
            NOBYPASSRLS;
    END IF;
END;
$$;

DO $$
BEGIN
    EXECUTE 'GRANT CONNECT ON DATABASE ' || quote_ident(current_database()) || ' TO ads_app';
END;
$$;

GRANT USAGE ON SCHEMA public TO ads_app;

REVOKE ALL PRIVILEGES ON TABLE
    users,
    user_profiles,
    categories,
    ads,
    ad_images,
    favorites,
    chats,
    messages,
    deals,
    reviews,
    audit_log
FROM ads_app;

GRANT SELECT, INSERT ON users TO ads_app;
GRANT UPDATE (email, password_hash) ON users TO ads_app;

GRANT SELECT, INSERT ON user_profiles TO ads_app;
GRANT UPDATE (display_name, phone, city, avatar_url, updated_at) ON user_profiles TO ads_app;

GRANT SELECT ON categories TO ads_app;

GRANT SELECT, INSERT ON ads TO ads_app;
GRANT UPDATE (title, description, price, category_id, status, updated_at) ON ads TO ads_app;

GRANT SELECT, INSERT, UPDATE, DELETE ON ad_images TO ads_app;

GRANT SELECT, INSERT, DELETE ON favorites TO ads_app;

GRANT SELECT, INSERT ON chats TO ads_app;

GRANT SELECT, INSERT ON messages TO ads_app;
GRANT UPDATE (read_at) ON messages TO ads_app;

GRANT SELECT ON deals TO ads_app;
GRANT SELECT ON reviews TO ads_app;
GRANT SELECT ON audit_log TO ads_app;

REVOKE ALL PRIVILEGES ON SEQUENCE
    users_user_id_seq,
    ads_ad_id_seq,
    ad_images_image_id_seq,
    chats_chat_id_seq,
    messages_message_id_seq
FROM ads_app;

GRANT USAGE, SELECT ON SEQUENCE
    users_user_id_seq,
    ads_ad_id_seq,
    ad_images_image_id_seq,
    chats_chat_id_seq,
    messages_message_id_seq
TO ads_app;

REVOKE ALL ON FUNCTION request_deal(BIGINT, BIGINT) FROM PUBLIC;
REVOKE ALL ON FUNCTION accept_deal(BIGINT, BIGINT) FROM PUBLIC;
REVOKE ALL ON FUNCTION cancel_deal(BIGINT, BIGINT, TEXT) FROM PUBLIC;
REVOKE ALL ON FUNCTION confirm_deal(BIGINT, BIGINT) FROM PUBLIC;
REVOKE ALL ON FUNCTION submit_review(BIGINT, BIGINT, INTEGER, TEXT) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION request_deal(BIGINT, BIGINT) TO ads_app;
GRANT EXECUTE ON FUNCTION accept_deal(BIGINT, BIGINT) TO ads_app;
GRANT EXECUTE ON FUNCTION cancel_deal(BIGINT, BIGINT, TEXT) TO ads_app;
GRANT EXECUTE ON FUNCTION confirm_deal(BIGINT, BIGINT) TO ads_app;
GRANT EXECUTE ON FUNCTION submit_review(BIGINT, BIGINT, INTEGER, TEXT) TO ads_app;

REVOKE ALL ON FUNCTION fn_set_updated_at() FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_audit_ads_deals() FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_messages_read_at_guard() FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_ads_guard() FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_deals_guard() FROM PUBLIC;
REVOKE ALL ON FUNCTION fn_reviews_guard() FROM PUBLIC;
