-- Run as the schema owner. Safe to repeat on a pre-existing database.
BEGIN;
GRANT CONNECT ON DATABASE ads_db TO ads_app;
GRANT USAGE ON SCHEMA public TO ads_app;
GRANT SELECT ON categories, users, user_profiles TO ads_app;
GRANT INSERT ON users, user_profiles TO ads_app;
GRANT UPDATE (display_name, phone, city, avatar_url, updated_at) ON user_profiles TO ads_app;
GRANT USAGE ON SEQUENCE users_user_id_seq TO ads_app;
GRANT SELECT ON ads, ad_images, favorites, chats, messages, deals, reviews TO ads_app;
GRANT INSERT (seller_id, category_id, title, description, price) ON ads TO ads_app;
GRANT UPDATE (title, description, price, category_id, updated_at, status) ON ads TO ads_app;
GRANT INSERT, DELETE ON ad_images, favorites TO ads_app;
GRANT INSERT ON chats, messages TO ads_app;
GRANT UPDATE (read_at) ON messages TO ads_app;
GRANT USAGE ON SEQUENCE ads_ad_id_seq, ad_images_image_id_seq,
    chats_chat_id_seq, messages_message_id_seq TO ads_app;
COMMIT;
