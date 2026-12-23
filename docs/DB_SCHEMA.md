## Общие моменты

- Внешние ключи — `BIGINT`, для всех указано `ON UPDATE NO ACTION`.
- Даты и время — `TIMESTAMPTZ`, обычно со значением по умолчанию `NOW()`.
- Деньги — `NUMERIC(12, 2)`.
- Статусы объявлений и сделок хранятся как `VARCHAR(20)` с проверкой через `CHECK`.
- Email и название категории уникальны без учёта регистра.
- Пользователи, объявления, сделки и отзывы физически не удаляются.

## Таблицы

### users — пользователи

Поля:
- `user_id` — BIGINT, PK, identity;
- `email` — VARCHAR(255) NOT NULL, уникальный без учёта регистра;
- `password_hash` — VARCHAR(255) NOT NULL, хранится только хеш пароля;
- `is_active` — BOOLEAN NOT NULL DEFAULT TRUE;
- `created_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().

Ограничения и индексы:
- PK: `users_pkey`;
- уникальный индекс `unique_users_email_lower` по `LOWER(email)`.

Особенности:
- неактивный пользователь не может создавать объявления, сделки и сообщения;
- `is_active` меняется через maintenance-скрипты или SQL, не через API.

### categories — категории объявлений

Поля:
- `category_id` — BIGINT, PK, identity;
- `name` — VARCHAR(100) NOT NULL, непустое, уникальное без учёта регистра;
- `description` — TEXT;
- `is_active` — BOOLEAN NOT NULL DEFAULT TRUE;
- `created_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().

Ограничения и индексы:
- PK: `categories_pkey`;
- CHECK на непустое имя: `BTRIM(name) <> ''`;
- уникальный индекс `unique_categories_name_lower` по `LOWER(name)`.

Особенности:
- без вложенных категорий;
- если на категорию ссылаются объявления, удалить её нельзя (`ON DELETE RESTRICT`);
- деактивация категорий выполняется SQL-запросами.

### user_profiles — профили пользователей

Поля:
- `user_id` — BIGINT, PK и одновременно FK на `users`;
- `display_name` — VARCHAR(100) NOT NULL;
- `phone` — VARCHAR(20), уникальный, может быть NULL;
- `city` — VARCHAR(100);
- `avatar_url` — TEXT;
- `updated_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().

Связи:
- `user_profiles.user_id -> users.user_id`;
- `ON DELETE CASCADE`, `ON UPDATE NO ACTION`;
- связь 1:1 с `users`;
- PK: `user_profiles_pkey`;
- уникальность телефона: `user_profiles_phone_key`.

### ads — объявления

Поля:
- `ad_id` — BIGINT, PK, identity;
- `seller_id` — BIGINT NOT NULL, FK на `users`;
- `category_id` — BIGINT NOT NULL, FK на `categories`;
- `title` — VARCHAR(150) NOT NULL, непустое;
- `description` — TEXT NOT NULL, непустое;
- `price` — NUMERIC(12, 2) NOT NULL, CHECK `price >= 0`;
- `status` — VARCHAR(20) NOT NULL DEFAULT 'active';
- `created_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW();
- `updated_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().

Статусы:
- `active` — доступно для покупки;
- `reserved` — зарезервировано под сделку;
- `hidden` — скрыто владельцем;
- `sold` — продано.

Связи:
- `ads.seller_id -> users.user_id`, `ON DELETE RESTRICT`;
- `ads.category_id -> categories.category_id`, `ON DELETE RESTRICT`;
- PK: `ads_pkey`.

Особенности:
- продавца после создания объявления менять нельзя;
- редактирование и переходы статусов дополнительно проверяются триггерами и функциями.

### ad_images — изображения объявлений

Поля:
- `image_id` — BIGINT, PK, identity;
- `ad_id` — BIGINT NOT NULL, FK на `ads`;
- `image_url` — TEXT NOT NULL;
- `sort_order` — SMALLINT NOT NULL, CHECK `sort_order >= 0`.

Связи и ограничения:
- `ad_images.ad_id -> ads.ad_id`, `ON DELETE CASCADE`;
- PK: `ad_images_pkey`;
- UNIQUE `(ad_id, sort_order)` — индекс `unique_ad_images_ad_sort_order`.

### favorites — избранное

Поля:
- `user_id` — BIGINT NOT NULL, FK на `users`;
- `ad_id` — BIGINT NOT NULL, FK на `ads`;
- `created_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().

Связи и ограничения:
- составной PK `pk_favorites`: `(user_id, ad_id)`;
- `user_id -> users.user_id`, `ON DELETE CASCADE`;
- `ad_id -> ads.ad_id`, `ON DELETE CASCADE`;
- один пользователь может добавить объявление только один раз;
- запрет добавлять своё объявление проверяется в приложении при добавлении в избранное.

### chats — чаты

Поля:
- `chat_id` — BIGINT, PK, identity;
- `ad_id` — BIGINT NOT NULL, FK на `ads`;
- `buyer_id` — BIGINT NOT NULL, FK на `users`;
- `created_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().

Связи и ограничения:
- `chats.ad_id -> ads.ad_id`, `ON DELETE RESTRICT`;
- `chats.buyer_id -> users.user_id`, `ON DELETE RESTRICT`;
- PK: `chats_pkey`;
- UNIQUE `(ad_id, buyer_id)` — индекс `unique_chats_ad_buyer`;
- продавец отдельно не хранится, он определяется через `ads.seller_id`;
- запрет открыть чат по собственному объявлению проверяется в приложении.

### messages — сообщения

Поля:
- `message_id` — BIGINT, PK, identity;
- `chat_id` — BIGINT NOT NULL, FK на `chats`;
- `sender_id` — BIGINT NOT NULL, FK на `users`;
- `body` — TEXT NOT NULL;
- `sent_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().
- `read_at` — TIMESTAMPTZ NULL; `NULL` означает, что сообщение не прочитано;

Ограничения:
- CHECK на текст: после `BTRIM` длина от 1 до 2000 символов;
- `messages.chat_id -> chats.chat_id`, `ON DELETE CASCADE`;
- `messages.sender_id -> users.user_id`, `ON DELETE RESTRICT`;
- PK: `messages_pkey`.
- CHECK `read_at IS NULL OR read_at >= sent_at`;

Особенности:
- писать в чат могут только покупатель и продавец;
- отправитель должен быть активным пользователем;
- отметить сообщение прочитанным может только получатель (не отправитель);
- изменять у сообщения можно только `read_at`, остальные поля неизменяемы;
- проверка отметки о прочтении выполняется триггером trg_messages_read_at_guard; доступ к чату, отправка сообщений и активность пользователя проверяются в приложении.

### deals — сделки

Поля:
- `deal_id` — BIGINT, PK, identity;
- `ad_id` — BIGINT NOT NULL, FK на `ads`;
- `buyer_id` — BIGINT NOT NULL, FK на `users`;
- `status` — VARCHAR(20) NOT NULL DEFAULT 'pending';
- `deal_price` — NUMERIC(12, 2) NOT NULL, CHECK `deal_price >= 0`;
- `created_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW();
- `accepted_at` — TIMESTAMPTZ;
- `buyer_confirmed_at` — TIMESTAMPTZ;
- `seller_confirmed_at` — TIMESTAMPTZ;
- `completed_at` — TIMESTAMPTZ;
- `cancelled_at` — TIMESTAMPTZ;
- `cancelled_by_user_id` — BIGINT, FK на `users`;
- `cancel_reason` — TEXT.

Статусы:
- `pending` — заявка создана, ждёт продавца;
- `accepted` — продавец принял заявку;
- `completed` — завершена, оба участника подтвердили;
- `cancelled` — отменена или отклонена.

Связи и индексы:
- `deals.ad_id -> ads.ad_id`, `ON DELETE RESTRICT`;
- `deals.buyer_id -> users.user_id`, `ON DELETE RESTRICT`;
- `deals.cancelled_by_user_id -> users.user_id`, `ON DELETE RESTRICT`;
- PK: `deals_pkey`;
- частичный уникальный индекс `unique_deals_one_active_per_ad` на `ad_id` для статусов `pending` и `accepted`.

Особенности:
- `deal_price` фиксирует цену объявления на момент создания сделки;
- продавец определяется через `ads.seller_id`;
- при создании сделки объявление сразу становится `reserved`;
- при отмене объявление возвращается в `active`;
- после двух подтверждений сделка становится `completed`, а объявление — `sold`;
- переходы статусов и проверки выполняются функциями и триггерами.

### reviews — отзывы

Поля:
- `review_id` — BIGINT, PK, identity;
- `deal_id` — BIGINT NOT NULL, FK на `deals`;
- `author_id` — BIGINT NOT NULL, FK на `users`;
- `rating` — SMALLINT NOT NULL, CHECK от 1 до 5;
- `comment` — TEXT;
- `created_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW().

Связи и ограничения:
- `reviews.deal_id -> deals.deal_id`, `ON DELETE RESTRICT`;
- `reviews.author_id -> users.user_id`, `ON DELETE RESTRICT`;
- PK: `reviews_pkey`;
- UNIQUE `(deal_id, author_id)` — индекс `unique_reviews_deal_author`.

Особенности:
- отзывы двусторонние: покупатель пишет о продавце, продавец о покупателе;
- получатель отзыва не хранится, а определяется как вторая сторона сделки;
- один участник может оставить только один отзыв по сделке;
- оставить отзыв можно только по завершённой сделке;
- проверка выполняется функцией/триггером.

### audit_log — журнал аудита

Поля:
- `audit_id` — BIGINT, PK, identity;
- `entity_type` — VARCHAR(30) NOT NULL, только `ads` или `deals`;
- `entity_id` — BIGINT NOT NULL;
- `operation_type` — VARCHAR(10) NOT NULL: `INSERT`, `UPDATE` или `DELETE`;
- `changed_at` — TIMESTAMPTZ NOT NULL DEFAULT NOW();
- `old_data` — JSONB;
- `new_data` — JSONB;
- `actor_user_id` — BIGINT, FK на `users`, может быть NULL.

Связи и особенности:
- `audit_log.actor_user_id -> users.user_id`, `ON DELETE RESTRICT`;
- PK: `audit_log_pkey`;
- у `entity_id` нет внешнего ключа, потому что он может ссылаться и на `ads`, и на `deals`;
- для системных операций `actor_user_id` может быть NULL;
- записи аудита не должны изменяться и удаляться приложением.

## Индексы

Всего 25 индексов: 11 по первичным ключам, 7 уникальных, 7 вспомогательных.

По первичным ключам:
`users_pkey`, `categories_pkey`, `user_profiles_pkey`, `ads_pkey`,
`ad_images_pkey`, `pk_favorites`, `chats_pkey`, `messages_pkey`,
`deals_pkey`, `reviews_pkey`, `audit_log_pkey`.

Уникальные:
- `unique_users_email_lower` — `LOWER(email)` в `users`;
- `unique_categories_name_lower` — `LOWER(name)` в `categories`;
- `user_profiles_phone_key` — `phone` в `user_profiles`;
- `unique_ad_images_ad_sort_order` — `(ad_id, sort_order)` в `ad_images`;
- `unique_chats_ad_buyer` — `(ad_id, buyer_id)` в `chats`;
- `unique_reviews_deal_author` — `(deal_id, author_id)` в `reviews`;
- `unique_deals_one_active_per_ad` — `ad_id` в `deals` только для `pending` и `accepted`.

## Удаление данных

- Профиль, изображения, избранное и сообщения удаляются каскадно вместе с родителем.
- Категории, чаты, сделки, отзывы и аудит защищены от каскадного удаления.
- Пользователи, объявления, сделки и отзывы через приложение не удаляются.
