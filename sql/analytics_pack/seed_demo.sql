BEGIN;
TRUNCATE TABLE audit_log, reviews, deals, messages, chats, favorites,
 ad_images, ads, user_profiles, users RESTART IDENTITY CASCADE;

INSERT INTO users (email, password_hash, is_active, created_at)
SELECT 'demo_user_'||g||'@example.test',
       '$2b$12$demo_hash_not_for_authentication_'||g,
       (g % 25 <> 0), NOW() - (g||' days')::interval
FROM generate_series(1,1200) g;

INSERT INTO user_profiles (user_id, display_name, phone, city)
SELECT user_id, 'Пользователь '||user_id,
       '+7000'||LPAD(user_id::text,7,'0'),
       (ARRAY['Москва','Казань','Томск','Самара','Екатеринбург'])[1+user_id%5]
FROM users;

INSERT INTO ads (seller_id,category_id,title,description,price,status,created_at,updated_at)
SELECT
        1 + ((g * 17) % 1200),
        c.category_id,
       'Тестовое объявление №'||g,
       'Описание тестового объявления №'||g||'. Данные для аналитики.',
       (500+((g*137)%250000))::numeric(12,2),
       CASE
          WHEN g <= 500 THEN
               CASE
                    WHEN g % 5 IN (0, 1) THEN 'reserved'
                    WHEN g % 5 IN (2, 3) THEN 'sold'
                    ELSE 'active'
               END
          WHEN g % 13 = 0 THEN 'sold'
          WHEN g % 11 = 0 THEN 'hidden'
          WHEN g % 7 = 0 THEN 'reserved'
          ELSE 'active'
       END,
       NOW()-((g%720)||' days')::interval,
       NOW()-((g%90)||' days')::interval
FROM generate_series(1,1000) g
JOIN categories c
    ON c.name = (ARRAY[
        'Электроника',
        'Спорт',
        'Для дома',
        'Одежда',
        'Транспорт',
        'Книги',
        'Хобби',
        'Детские товары',
        'Красота',
        'Другое'
    ])[1 + ((g * 7) % 10)];

INSERT INTO ad_images (ad_id,image_url,sort_order)
SELECT ad_id,'https://example.test/images/ad-'||ad_id||'.jpg',0
FROM ads WHERE ad_id%3<>0;

INSERT INTO favorites (user_id,ad_id,created_at)
SELECT 1+((g*19)%1200),1+((g*23)%1000),NOW()-((g%300)||' days')::interval
FROM generate_series(1,2200) g ON CONFLICT DO NOTHING;

INSERT INTO chats (ad_id,buyer_id,created_at)
SELECT a.ad_id,1+((a.ad_id*29)%1200),a.created_at+interval '1 day'
FROM ads a
WHERE a.ad_id%2=0 AND a.seller_id<>1+((a.ad_id*29)%1200)
ON CONFLICT (ad_id,buyer_id) DO NOTHING;

INSERT INTO messages (chat_id,sender_id,body,sent_at)
SELECT c.chat_id,CASE WHEN g%2=0 THEN c.buyer_id ELSE a.seller_id END,
       'Демонстрационное сообщение '||g,c.created_at+(g||' hours')::interval
FROM chats c JOIN ads a ON a.ad_id=c.ad_id CROSS JOIN generate_series(1,2) g;

INSERT INTO deals (ad_id,buyer_id,status,deal_price,created_at,accepted_at,
 buyer_confirmed_at,seller_confirmed_at,completed_at,cancelled_at,cancelled_by_user_id,cancel_reason)
SELECT a.ad_id,1+((a.ad_id*31)%1200),
       CASE WHEN a.ad_id%5=0 THEN 'pending' WHEN a.ad_id%5=1 THEN 'accepted'
            WHEN a.ad_id%5 IN (2,3) THEN 'completed' ELSE 'cancelled' END,
       a.price*(0.90+((a.ad_id%20)::numeric/100)),
       a.created_at+interval '2 days',
       CASE WHEN a.ad_id%5<>0 THEN a.created_at+interval '3 days' END,
       CASE WHEN a.ad_id%5 IN (2,3) THEN a.created_at+interval '5 days' END,
       CASE WHEN a.ad_id%5 IN (2,3) THEN a.created_at+interval '6 days' END,
       CASE WHEN a.ad_id%5 IN (2,3) THEN a.created_at+interval '6 days' END,
       CASE WHEN a.ad_id%5=4 THEN a.created_at+interval '4 days' END,
       CASE WHEN a.ad_id%5=4 THEN 1+((a.ad_id*31)%1200) END,
       CASE WHEN a.ad_id%5=4 THEN 'Покупатель отказался' END
FROM ads a
WHERE a.ad_id<=500 AND a.seller_id<>1+((a.ad_id*31)%1200);

INSERT INTO reviews (deal_id,author_id,rating,comment,created_at)
SELECT d.deal_id,d.buyer_id,1+(d.deal_id%5),
       'Демонстрационный отзыв по сделке '||d.deal_id,d.completed_at+interval '1 day'
FROM deals d WHERE d.status='completed';
COMMIT;

SELECT 'users' table_name,COUNT(*) row_count FROM users
UNION ALL SELECT 'ads',COUNT(*) FROM ads
UNION ALL SELECT 'deals',COUNT(*) FROM deals
UNION ALL SELECT 'favorites',COUNT(*) FROM favorites
UNION ALL SELECT 'chats',COUNT(*) FROM chats
UNION ALL SELECT 'messages',COUNT(*) FROM messages
UNION ALL SELECT 'reviews',COUNT(*) FROM reviews;