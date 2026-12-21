### Таблица `users`

Первичный ключ: `user_id`.

`user_id -> email, password_hash, is_active, created_at`

Идентификатор пользователя однозначно определяет все остальные атрибуты его записи.

Дополнительное ограничение: `email` уникален.

### Таблица `user_profiles`

Первичный ключ: `user_id`.

`user_id -> display_name, phone, city, avatar_url, updated_at`

Идентификатор пользователя однозначно определяет данные его профиля.

### Таблица `categories`

Первичный ключ: `category_id`.

`category_id -> name, description, is_active, created_at`

Идентификатор категории однозначно определяет её атрибуты.

Дополнительное ограничение: `name` уникален.

### Таблица `ads`

Первичный ключ: `ad_id`.

`ad_id -> seller_id, category_id, title, description, price, status, created_at, updated_at`

Идентификатор объявления однозначно определяет все его атрибуты.

### Таблица `ad_images`

Первичный ключ: `image_id`.

`image_id -> ad_id, image_url, sort_order`

Идентификатор изображения однозначно определяет объявление, к которому оно относится, ссылку на изображение и порядок его отображения.

Дополнительное ограничение: комбинация `(ad_id, sort_order)` уникальна.

### Таблица `favorites`

Составной первичный ключ: `(user_id, ad_id)`.

`(user_id, ad_id) -> created_at`

Комбинация идентификатора пользователя и идентификатора объявления однозначно определяет запись об добавлении объявления в избранное.

### Таблица `chats`

Первичный ключ: `chat_id`.

`chat_id -> ad_id, buyer_id, created_at`

Идентификатор чата однозначно определяет объявление, покупателя и дату создания чата.

Дополнительное ограничение: комбинация `(ad_id, buyer_id)` уникальна.

Следовательно:

`(ad_id, buyer_id) -> chat_id, created_at`

### Таблица `messages`

Первичный ключ: `message_id`.

`message_id -> chat_id, sender_id, body, sent_at, read_at`

Идентификатор сообщения однозначно определяет чат, отправителя, содержание и время отправки сообщения.

### Таблица `deals`

Первичный ключ: `deal_id`.

`deal_id -> ad_id, buyer_id, status, deal_price, created_at, accepted_at, buyer_confirmed_at, seller_confirmed_at, completed_at, cancelled_at, cancelled_by_user_id, cancel_reason`

Идентификатор сделки однозначно определяет её атрибуты.

### Таблица `reviews`

Первичный ключ: `review_id`.

`review_id -> deal_id, author_id, rating, comment, created_at`

Идентификатор отзыва однозначно определяет сделку, автора, оценку, комментарий и дату создания.

Дополнительное ограничение: комбинация `(deal_id, author_id)` уникальна.

### Служебная таблица `audit_log`

Первичный ключ: `audit_id`.

`audit_id -> entity_type, entity_id, operation_type, changed_at, old_data, new_data, actor_user_id`

Идентификатор записи аудита однозначно определяет сведения о зафиксированном изменении.
